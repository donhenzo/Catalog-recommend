"""
CatalogRecommend.py — Entry point for the CatalogRecommend toolchain.

Part of the IAM Engineering Portfolio · Identity Governance Toolchain.

This tool reads an identity snapshot (from Microsoft Graph or CSV files),
groups identities into peer cohorts by department and employment type,
scores group membership frequency, validates candidates against governance
policy, and produces two output files:
    - packages_recommended.json  (machine-readable, consumed by JML engine)
    - packages_recommended.md    (human-readable implementation guide)

Usage — offline mode (no Graph connection required):
    python CatalogRecommend.py \
        --mode offline \
        --users-path   ./input/users.csv \
        --groups-path  ./input/groups.csv \
        --members-path ./input/group_members.csv \
        --entitlement-model ./Rules.json \
        --output-dir   ./output

Usage — online mode (requires az login or managed identity):
    python CatalogRecommend.py \
        --mode online \
        --entitlement-model ./Rules.json \
        --output-dir ./output
"""

from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path
from typing import Any
from collectors import csv_collector, graph_collector
from engine import (
    adoption_scanner,
    build_cohorts,
    frequency_scorer,
    overlap_detector,
    policy_filter,
    privilege_classifier,
    subrole_detector,
)
from output import json_writer, markdown_writer


def build_parser() -> argparse.ArgumentParser:
    """Define and return the CLI argument parser.

    Arguments are grouped into four sections:
        - mode selection (online vs offline)
        - offline mode inputs (the three CSV paths)
        - cohort filters (department and employment type)
        - scoring thresholds (core, common, absolute count, adoption, cohort size)

    All threshold defaults match the values defined in the spec.
    """
    p = argparse.ArgumentParser(
        prog="CatalogRecommend.py",
        description=(
            "Peer-group analysis tool for Entra Entitlement Management.\n"
            "Mines group membership patterns, validates against governance policy,\n"
            "and produces candidate access package definitions."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    # Mode controls whether we pull live from Graph or read from CSVs
    p.add_argument(
        "--mode",
        choices=["online", "offline"],
        required=True,
        help="online: pull from Microsoft Graph. offline: read from CSV files.",
    )

    # Offline inputs — all three are required when --mode offline is set.
    # Validated in validate_args() after parsing.
    offline = p.add_argument_group("offline mode inputs")
    offline.add_argument(
        "--users-path",
        metavar="PATH",
        help="Path to users.csv (required when --mode offline)",
    )
    offline.add_argument(
        "--groups-path",
        metavar="PATH",
        help="Path to groups.csv (required when --mode offline)",
    )
    offline.add_argument(
        "--members-path",
        metavar="PATH",
        help="Path to group_members.csv (required when --mode offline)",
    )

    # Entitlement model — strongly recommended but optional.
    # When omitted, Step 5.5 (policy-aware filtering) is skipped entirely
    # and a warning is printed. Recommendations then reflect historical
    # assignments only — no governance validation is applied.
    p.add_argument(
        "--entitlement-model",
        metavar="PATH",
        default=None,
        help=(
            "Path to Rules.json. Strongly recommended — enables policy-aware "
            "filtering (Step 5.5). When omitted, recommendations reflect "
            "historical assignments only."
        ),
    )

    # Output directory — created automatically if it does not exist
    p.add_argument(
        "--output-dir",
        metavar="PATH",
        default="./results",
        help="Directory to write output files (default: ./results)",
    )

    # Cohort filters — narrow the run to a specific department or employment type.
    # Useful for targeted analysis without running the full tenant snapshot every time.
    filters = p.add_argument_group("cohort filters")
    filters.add_argument(
        "--department",
        metavar="NAME",
        default=None,
        help="Analyse only this department (e.g. Finance). Default: all.",
    )
    filters.add_argument(
        "--employment-type",
        metavar="TYPE",
        default=None,
        help="Analyse only this employment type (Employee / Contractor / Vendor). Default: all.",
    )

    # Scoring thresholds — control how entitlements are promoted to confidence tiers.
    # core-threshold:      frequency at or above this → CORE (high confidence)
    # common-threshold:    frequency at or above this → COMMON (needs review)
    # min-absolute-count:  holder count must also meet this for CORE/COMMON promotion
    # adoption-threshold:  tenant-wide adoption below which a group is flagged low adoption
    # min-cohort-size:     cohorts smaller than this are skipped entirely
    thresholds = p.add_argument_group("scoring thresholds")
    thresholds.add_argument(
        "--core-threshold",
        type=float,
        default=0.80,
        metavar="FLOAT",
        help="Frequency threshold for high confidence recommendations (default: 0.80)",
    )
    thresholds.add_argument(
        "--common-threshold",
        type=float,
        default=0.50,
        metavar="FLOAT",
        help="Frequency threshold for review recommendations (default: 0.50)",
    )
    thresholds.add_argument(
        "--specialist-threshold",
        type=float,
        default=0.20,
        metavar="FLOAT",
        help=(
            "Frequency threshold for specialist sub-team recommendations, "
            "applied only after a group clears --min-absolute-count (default: 0.20)"
        ),
    )
    thresholds.add_argument(
        "--min-absolute-count",
        type=int,
        default=3,
        metavar="INT",
        help="Minimum absolute holder count for any recommendation (default: 3)",
    )
    thresholds.add_argument(
        "--adoption-threshold",
        type=float,
        default=0.10,
        metavar="FLOAT",
        help="Groups below this tenant-wide adoption rate are flagged as low adoption (default: 0.10)",
    )
    thresholds.add_argument(
        "--min-cohort-size",
        type=int,
        default=2,
        metavar="INT",
        help="Minimum cohort size — smaller cohorts are skipped (default: 2)",
    )
    return p


def validate_args(args: argparse.Namespace) -> None:
    """Validate argument combinations after parsing.

    argparse handles type coercion. This function catches logical errors
    that argparse cannot — missing offline paths, threshold ranges, and
    the relationship between core and common thresholds.

    Exits with a clear error message if any check fails.
    """
    # Offline mode requires all three CSV paths
    if args.mode == "offline":
        missing = [
            flag
            for flag, val in [
                ("--users-path", args.users_path),
                ("--groups-path", args.groups_path),
                ("--members-path", args.members_path),
            ]
            if not val
        ]
        if missing:
            _exit(f"offline mode requires: {', '.join(missing)}")

    # Online mode has no additional required CLI arguments at this point.
    # Authentication is handled inside graph_collector.py via DefaultAzureCredential.
    # When online mode is fully implemented, any tenant-specific arguments
    # (e.g. tenant ID, specific Graph scopes) should be validated here.

    # Threshold range checks
    if not (0.0 < args.core_threshold <= 1.0):
        _exit("--core-threshold must be between 0.0 and 1.0")
    if not (0.0 < args.common_threshold <= 1.0):
        _exit("--common-threshold must be between 0.0 and 1.0")
    if not (0.0 < args.specialist_threshold <= 1.0):
        _exit("--specialist-threshold must be between 0.0 and 1.0")

    # common must be strictly below core — if they are equal the tier
    # distinction between CORE and COMMON collapses
    if args.common_threshold >= args.core_threshold:
        _exit("--common-threshold must be strictly less than --core-threshold")

    # specialist must be strictly below common — if they are equal or
    # higher, the SPECIALIST tier can never be reached because anything
    # at or above specialist_threshold would already qualify as COMMON
    if args.specialist_threshold >= args.common_threshold:
        _exit("--specialist-threshold must be strictly less than --common-threshold")

    if args.min_absolute_count < 1:
        _exit("--min-absolute-count must be >= 1")
    if args.min_cohort_size < 1:
        _exit("--min-cohort-size must be >= 1")
    if not (0.0 < args.adoption_threshold < 1.0):
        _exit("--adoption-threshold must be between 0.0 and 1.0")


def load_entitlement_model(path: str | None) -> dict[str, Any] | None:
    """Load and parse Rules.json from the given path.

    Returns the parsed entitlementModel section as a dict, or None if
    no path was provided (Step 5.5 will be skipped in that case).

    Exits cleanly if the file is missing or the JSON is malformed.
    """
    if path is None:
        return None

    rules_path = Path(path)
    if not rules_path.exists():
        _exit(f"--entitlement-model path not found: {rules_path}")

    with rules_path.open(encoding="utf-8") as fh:
        try:
            data = json.load(fh)
        except json.JSONDecodeError as exc:
            _exit(f"Failed to parse Rules.json: {exc}")

    if "entitlementModel" not in data:
        _exit("Rules.json does not contain an 'entitlementModel' key.")

    return data["entitlementModel"]


def run(args: argparse.Namespace) -> None:
    """Orchestrate the full analysis pipeline from data load to file output.

    Pipeline steps:
        1   — Load identity snapshot (online or offline)
        2   — Build peer cohorts by (department, employeeType)
        3   — Score entitlement frequency and assign confidence tiers
        4   — Sub-role discovery from SPECIALIST signals
        5   — Privilege classification (quietly excludes privileged groups)
        5.5 — Policy-aware filtering against entitlement model
        6   — Shared resource detection → AP_Corporate_Standard
        7   — Tenant-wide adoption scan → low adoption resources
        8   — Assemble final package schema (direct, inherited, effective, not_included)
        9   — Write JSON and Markdown output files
    """
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    thresholds = {
        "core":              args.core_threshold,
        "common":            args.common_threshold,
        "specialist":        args.specialist_threshold,
        "min_absolute_count": args.min_absolute_count,
        "adoption":          args.adoption_threshold,
        "min_cohort_size":   args.min_cohort_size,
    }

    entitlement_model = load_entitlement_model(args.entitlement_model)
    policy_validation_active = entitlement_model is not None

    if not policy_validation_active:
        print(
            "[WARNING] Policy validation skipped — entitlement model not provided.\n"
            "          Recommendations reflect historical assignments only.\n"
            "          Pass --entitlement-model ./Rules.json to enable Step 5.5.",
            file=sys.stderr,
        )

    # Step 1 — Load identity snapshot
    print(f"[1/9] Loading identity snapshot ({args.mode} mode)...")
    if args.mode == "offline":
        snapshot = csv_collector.load(
            users_path=args.users_path,
            groups_path=args.groups_path,
            members_path=args.members_path,
        )
    else:
        snapshot = graph_collector.load()

    users   = snapshot["users"]
    groups  = snapshot["groups"]
    members = snapshot["members"]
    print(
        f"      {len(users)} users · {len(groups)} groups · "
        f"{len(members)} membership records loaded."
    )

    # Build lookup indexes once — passed into engine modules so nothing
    # rebuilds the same structures independently.
    # groups_index  : groupId → group metadata record
    # members_index : userId  → list of groupIds held by that user
    groups_index: dict[str, dict[str, Any]] = {g["id"]: g for g in groups}
    members_index: dict[str, list[str]] = {}
    for m in members:
        members_index.setdefault(m["userId"], []).append(m["groupId"])

    # Step 2 — Build peer cohorts
    print("[2/9] Building cohorts...")
    cohorts, skipped_cohorts = build_cohorts.build(
        users=users,
        min_cohort_size=args.min_cohort_size,
        department_filter=args.department,
        employment_type_filter=args.employment_type,
    )
    print(
        f"      {len(cohorts)} cohorts ready · "
        f"{len(skipped_cohorts)} skipped (too small)."
    )

    # Steps 3–5.5 — Score, classify, and filter each cohort in turn
    print("[3/9] Scoring entitlements and applying confidence tiers...")
    candidate_packages: list[dict[str, Any]] = []

    # scored_by_cohort maps system_identifier → full scored list (all tiers).
    # Kept here so not_included assembly in Step 8 can reference what was
    # scored for each cohort without re-running the scorer.
    scored_by_cohort: dict[str, list[dict[str, Any]]] = {}

    for cohort in cohorts:
        dept     = cohort["department"]
        emp_type = cohort["employeeType"]
        system_id = f"AP_{dept}_{emp_type}"

        # Step 3 — frequency scoring and tier assignment
        scored = frequency_scorer.score(
            cohort=cohort,
            members_index=members_index,
            groups_index=groups_index,
            core_threshold=args.core_threshold,
            common_threshold=args.common_threshold,
            specialist_threshold=args.specialist_threshold,
            min_absolute_count=args.min_absolute_count,
        )
        scored_by_cohort[system_id] = scored

        core_common         = [e for e in scored if e["confidence"] in ("CORE", "COMMON")]
        specialist_entries  = [e for e in scored if e["confidence"] == "SPECIALIST"]

        # Step 4 — surface SPECIALIST entries as sub-role candidates.
        # A group only reaches SPECIALIST after first clearing the
        # min_absolute_count noise filter, then falling between
        # specialist_threshold and common_threshold by frequency. This
        # works the same way regardless of cohort size — a 4-of-11
        # sub-team (36%) and a 2-of-4 sub-team (50%, if specialist
        # threshold allowed it) are both genuine signals once they have
        # cleared the noise floor.
        sub_role_candidates = subrole_detector.detect(
            specialist_entries=specialist_entries,
            cohort=cohort,
        )

        # Step 5 — quietly exclude privileged groups before policy filtering.
        # Privileged groups are not candidates for standard packages.
        # excluded_privileged is collected globally below and surfaced
        # in its own report section.
        clean_candidates, excluded_privileged = privilege_classifier.classify(
            scored_entitlements=core_common,
            groups_index=groups_index,
            entitlement_model=entitlement_model,
        )

        # Step 5.5 — validate remaining candidates against governance policy.
        # When entitlement_model is None this returns (candidates, []) unchanged.
        validated, policy_violations = policy_filter.filter_candidates(
            candidates=clean_candidates,
            cohort=cohort,
            entitlement_model=entitlement_model,
        )

        # Assemble the initial package — direct_entitlements will be updated
        # by overlap_detector in Step 6. inherited, effective, and not_included
        # are populated in Step 8 after all upstream steps are complete.
        package = {
            "display_name":      f"{dept} {emp_type} Standard",
            "system_identifier": system_id,
            "cohort": {
                "department":    dept,
                "employment_type": emp_type,
            },
            "cohort_size":        len(cohort["members"]),
            "direct_entitlements": validated,
            "inherited_entitlements": [],
            "effective_entitlements": [],
            "not_included":      [],
            "sub_role_candidates": sub_role_candidates,
            "policy_violations":   policy_violations,
            "excluded_privileged": excluded_privileged,
        }
        candidate_packages.append(package)

    print(f"      {len(candidate_packages)} candidate packages built.")

    # Collect all excluded privileged entries across cohorts — deduplicated
    # by resource_id so a group appearing in multiple cohorts is listed once
    seen_privileged: set[str] = set()
    all_privileged_excluded: list[dict[str, Any]] = []
    for package in candidate_packages:
        for entry in package.get("excluded_privileged", []):
            if entry["resource_id"] not in seen_privileged:
                seen_privileged.add(entry["resource_id"])
                all_privileged_excluded.append(entry)

    # Step 6 — Shared resource detection → AP_Corporate_Standard
    print("[4/9] Detecting shared resources across cohorts...")
    shared_packages, candidate_packages, inherited_map = overlap_detector.detect(
        candidate_packages=candidate_packages,
    )
    if shared_packages:
        for sp in shared_packages:
            n = len(sp["recommended_entitlements"])
            print(f"      {sp['system_identifier']} proposed with {n} shared entitlement(s).")
    else:
        print("      No shared resources met the cross-cohort threshold.")

    # Step 7 — Tenant-wide adoption scan
    # Runs after overlap detection so already-recommended groups are excluded
    print("[5/9] Scanning tenant-wide adoption...")
    scan_results = adoption_scanner.scan(
        users=users,
        groups=groups,
        members=members,
        candidate_packages=candidate_packages,
        shared_packages=shared_packages,
        skipped_cohorts=skipped_cohorts,
        all_privileged_excluded=all_privileged_excluded,
        entitlement_model=entitlement_model,
        adoption_threshold=args.adoption_threshold,
    )
    privileged_resources     = scan_results["privileged_resources"]
    skipped_cohort_resources = scan_results["skipped_cohort_resources"]
    specialist_resources     = scan_results["specialist_resources"]
    legacy_resources         = scan_results["legacy_resources"]
    low_adoption_resources   = scan_results["low_adoption_resources"]
    print(
        f"      {len(privileged_resources)} privileged · "
        f"{len(skipped_cohort_resources)} skipped cohort · "
        f"{len(specialist_resources)} specialist · "
        f"{len(legacy_resources)} legacy · "
        f"{len(low_adoption_resources)} low adoption"
    )

    # Step 8 — Assemble final package schema
    # Populates inherited_entitlements, effective_entitlements, and not_included
    # for each package now that all upstream steps have completed.
    print("[6/9] Assembling final package definitions...")

    # Build lookups for every exclusion category so per-package not_included
    # reasons match the same priority order the adoption scanner used:
    # privileged > skipped cohort > specialist > legacy > low adoption.
    privileged_ids      = {r["resource_id"] for r in privileged_resources}
    skipped_cohort_ids  = {r["resource_id"] for r in skipped_cohort_resources}
    legacy_ids          = {r["resource_id"] for r in legacy_resources}
    low_adoption_ids    = {r["resource_id"] for r in low_adoption_resources}

    # Build a lookup of sub-role candidate group IDs per cohort
    sub_role_ids_by_cohort: dict[str, set[str]] = {
        p["system_identifier"]: {
            s["resource_id"] for s in p.get("sub_role_candidates", [])
        }
        for p in candidate_packages
    }

    for package in candidate_packages:
        system_id = package["system_identifier"]

        # Populate inherited_entitlements from the inherited_map.
        # Build a lookup of group_id → which shared package provides it
        # so the provided_by field is accurate for each inherited group.
        group_to_provider: dict[str, str] = {}
        for sp in shared_packages:
            for e in sp.get("recommended_entitlements", []):
                group_to_provider[e["resource_id"]] = sp["system_identifier"]

        inherited: list[dict[str, Any]] = []
        if system_id in inherited_map:
            for entry in inherited_map[system_id]:
                provider = group_to_provider.get(entry["resource_id"], "AP_Shared")
                inherited.append({
                    "display_name": entry["display_name"],
                    "resource_id":  entry["resource_id"],
                    "provided_by":  provider,
                })
        package["inherited_entitlements"] = inherited

        # Derive effective_entitlements — slim read-only view of direct + inherited.
        # Consumers should never modify this list — derive it from direct and inherited.
        effective: list[dict[str, Any]] = []
        for e in package["direct_entitlements"]:
            effective.append({
                "display_name": e["display_name"],
                "resource_id":  e["resource_id"],
                "source":       "direct",
            })
        for e in inherited:
            effective.append({
                "display_name": e["display_name"],
                "resource_id":  e["resource_id"],
                "source":       "inherited",
                "provided_by":  e["provided_by"],
            })
        package["effective_entitlements"] = effective

        # Build not_included — groups that were scored for this cohort but
        # ended up in none of direct, inherited, sub_role_candidates, or violations.
        # These are groups the engine deliberately left out of this package.
        direct_ids    = {e["resource_id"] for e in package["direct_entitlements"]}
        inherited_ids = {e["resource_id"] for e in inherited}
        violation_ids = {v["resource_id"] for v in package.get("policy_violations", [])}
        sub_role_ids  = sub_role_ids_by_cohort.get(system_id, set())

        # All group IDs that appeared in this cohort's scoring
        all_scored_ids = {e["resource_id"] for e in scored_by_cohort.get(system_id, [])}

        # Groups accounted for in some output category — exclude from not_included
        accounted_for = direct_ids | inherited_ids | violation_ids | sub_role_ids

        not_included: list[dict[str, Any]] = []
        for entry in scored_by_cohort.get(system_id, []):
            group_id = entry["resource_id"]
            if group_id in accounted_for:
                continue

            # Reason assignment follows the same priority order as
            # adoption_scanner's classification: privileged > skipped
            # cohort > specialist > legacy > low adoption > fallback.
            if group_id in privileged_ids:
                reason = "Privileged resource"
            elif group_id in skipped_cohort_ids:
                reason = "Held only by members of a skipped cohort"
            elif group_id in sub_role_ids:
                reason = "Recommended as a dedicated specialist package"
            elif group_id in legacy_ids:
                reason = "Legacy naming pattern"
            elif group_id in low_adoption_ids:
                reason = "Low tenant-wide adoption"
            else:
                reason = "Outside recommendation scope"

            not_included.append({
                "display_name": entry["display_name"],
                "resource_id":  group_id,
                "reason":       reason,
            })

        package["not_included"] = not_included

    # Step 9 — Write output files
    print("[7/9] Writing JSON output...")
    json_path = json_writer.write(
        output_dir=output_dir,
        candidate_packages=candidate_packages,
        shared_packages=shared_packages,
        privileged_resources=privileged_resources,
        skipped_cohort_resources=skipped_cohort_resources,
        specialist_resources=specialist_resources,
        legacy_resources=legacy_resources,
        low_adoption_resources=low_adoption_resources,
        skipped_cohorts=skipped_cohorts,
        thresholds=thresholds,
        input_mode=args.mode,
        policy_validation_active=policy_validation_active,
    )
    print(f"      Written: {json_path}")

    print("[8/9] Writing Markdown report...")
    md_path = markdown_writer.write(
        output_dir=output_dir,
        candidate_packages=candidate_packages,
        shared_packages=shared_packages,
        privileged_resources=privileged_resources,
        skipped_cohort_resources=skipped_cohort_resources,
        specialist_resources=specialist_resources,
        legacy_resources=legacy_resources,
        low_adoption_resources=low_adoption_resources,
        skipped_cohorts=skipped_cohorts,
        input_mode=args.mode,
        policy_validation_active=policy_validation_active,
        thresholds=thresholds,
    )
    print(f"      Written: {md_path}")

    print("[9/9] Done.")
    _print_summary(
        candidate_packages, shared_packages, privileged_resources,
        skipped_cohort_resources, specialist_resources, legacy_resources,
        low_adoption_resources, skipped_cohorts,
    )


def _print_summary(
    candidate_packages: list[dict[str, Any]],
    shared_packages: list[dict[str, Any]],
    privileged_resources: list[dict[str, Any]],
    skipped_cohort_resources: list[dict[str, Any]],
    specialist_resources: list[dict[str, Any]],
    legacy_resources: list[dict[str, Any]],
    low_adoption_resources: list[dict[str, Any]],
    skipped_cohorts: list[dict[str, Any]],
) -> None:
    """Print a run summary to stdout.

    Aggregates counts across all candidate packages so the reviewer
    can see the overall shape before opening the output files.
    """
    total_violations = sum(len(p.get("policy_violations", [])) for p in candidate_packages)
    total_subroles   = sum(len(p.get("sub_role_candidates", [])) for p in candidate_packages)

    print()
    print("=" * 60)
    print("  CATALOG RECOMMEND — RUN SUMMARY")
    print("=" * 60)
    print(f"  Shared packages       : {len(shared_packages)}")
    print(f"  Candidate packages    : {len(candidate_packages)}")
    print(f"  Policy violations     : {total_violations}")
    print(f"  Sub-role candidates   : {total_subroles}")
    print(f"  Privileged excluded   : {len(privileged_resources)}")
    print(f"  Skipped cohort groups : {len(skipped_cohort_resources)}")
    print(f"  Specialist resources  : {len(specialist_resources)}")
    print(f"  Legacy resources      : {len(legacy_resources)}")
    print(f"  Low adoption resources: {len(low_adoption_resources)}")
    print(f"  Skipped cohorts       : {len(skipped_cohorts)}")
    print("=" * 60)

    if total_violations:
        print("\n  [!] Policy violations found — cross-reference Validation Engine findings.")


def _exit(message: str) -> None:
    """Print an error message to stderr and exit with code 1."""
    print(f"[ERROR] {message}", file=sys.stderr)
    sys.exit(1)


if __name__ == "__main__":
    parser = build_parser()
    args   = parser.parse_args()
    validate_args(args)
    run(args)