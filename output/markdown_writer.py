"""
markdown_writer.py — Writes packages_recommended.md.

Produces an implementation guide for an IAM engineer building access packages
in Entra Entitlement Management. Every section answers one question:
    "What do I create?"

Report structure:
    1. Executive summary
    2. Shared packages (Corporate Standard and cluster packages)
    3. Package definitions — one per cohort
    4. Policy violations
    5. Optional sub-packages
    6. Resources excluded from standard packages (five categories)
    7. Deployment checklist
    8. Technical appendix
"""

from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

OUTPUT_FILENAME = "packages_recommended.md"


def write(
    output_dir: Path,
    candidate_packages: list[dict[str, Any]],
    shared_packages: list[dict[str, Any]],
    privileged_resources: list[dict[str, Any]],
    skipped_cohort_resources: list[dict[str, Any]],
    specialist_resources: list[dict[str, Any]],
    legacy_resources: list[dict[str, Any]],
    low_adoption_resources: list[dict[str, Any]],
    skipped_cohorts: list[dict[str, Any]],
    input_mode: str,
    policy_validation_active: bool,
    thresholds: dict[str, Any] | None = None,
) -> Path:
    """Render the full pipeline result as an implementation guide."""
    sections: list[str] = []

    all_violations = [
        (p["cohort"], v)
        for p in candidate_packages
        for v in p.get("policy_violations", [])
    ]
    all_sub_roles = [
        (p["cohort"], s)
        for p in candidate_packages
        for s in p.get("sub_role_candidates", [])
    ]

    sections.append(_render_header(
        candidate_packages=candidate_packages,
        shared_packages=shared_packages,
        privileged_resources=privileged_resources,
        skipped_cohort_resources=skipped_cohort_resources,
        specialist_resources=specialist_resources,
        legacy_resources=legacy_resources,
        low_adoption_resources=low_adoption_resources,
        skipped_cohorts=skipped_cohorts,
        input_mode=input_mode,
        policy_validation_active=policy_validation_active,
    ))

    for sp in shared_packages:
        sections.append(_render_shared_package(sp))

    for package in candidate_packages:
        sections.append(_render_package(package))

    if all_violations:
        sections.append(_render_policy_violations(all_violations))

    if all_sub_roles:
        sections.append(_render_subrole_opportunities(all_sub_roles))

    sections.append(_render_exclusions(
        privileged_resources=privileged_resources,
        skipped_cohort_resources=skipped_cohort_resources,
        specialist_resources=specialist_resources,
        legacy_resources=legacy_resources,
        low_adoption_resources=low_adoption_resources,
        min_cohort_size=thresholds.get("min_cohort_size", 2) if thresholds else 2,
    ))

    sections.append(_render_deployment_checklist(
        candidate_packages=candidate_packages,
        shared_packages=shared_packages,
        all_violations=all_violations,
        all_sub_roles=all_sub_roles,
        review_count=sum(
            len([e for e in p.get("direct_entitlements", []) if e.get("confidence") == "COMMON"])
            for p in candidate_packages
        ),
    ))

    sections.append(_render_technical_appendix(
        skipped_cohorts=skipped_cohorts,
        thresholds=thresholds,
    ))

    out_path = output_dir / OUTPUT_FILENAME
    with out_path.open("w", encoding="utf-8") as fh:
        fh.write("\n\n---\n\n".join(s for s in sections if s))

    return out_path


def _render_header(
    candidate_packages: list[dict[str, Any]],
    shared_packages: list[dict[str, Any]],
    privileged_resources: list[dict[str, Any]],
    skipped_cohort_resources: list[dict[str, Any]],
    specialist_resources: list[dict[str, Any]],
    legacy_resources: list[dict[str, Any]],
    low_adoption_resources: list[dict[str, Any]],
    skipped_cohorts: list[dict[str, Any]],
    input_mode: str,
    policy_validation_active: bool,
) -> str:
    """Render the document header and executive summary table."""
    date_str   = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    policy_str = "Active" if policy_validation_active else "Skipped — no entitlement model provided"

    total_violations = sum(len(p.get("policy_violations", [])) for p in candidate_packages)

    standard_packages = sum(
        1 for p in candidate_packages
        if p.get("direct_entitlements") or p.get("inherited_entitlements")
    ) + len(shared_packages)

    review_count = sum(
        len([e for e in p.get("direct_entitlements", []) if e.get("confidence") == "COMMON"])
        for p in candidate_packages
    )

    total_excluded = (
        len(privileged_resources) +
        len(skipped_cohort_resources) +
        len(specialist_resources) +
        len(legacy_resources) +
        len(low_adoption_resources)
    )

    lines = [
        "# Access Package Implementation Guide",
        f"Generated: {date_str} | Source: {input_mode} | Policy validation: {policy_str}",
        "",
        "## Summary",
        "",
        "| | |",
        "|---|---|",
        f"| Standard packages to create | {standard_packages} |",
        f"| Optional sub-packages | {len(specialist_resources)} |",
        f"| Entitlements requiring business review | {review_count} |",
        f"| Policy violations to remediate | {total_violations} |",
        f"| Resources excluded from packages | {total_excluded} |",
        f"| Cohorts skipped (too small) | {len(skipped_cohorts)} |",
    ]

    if not policy_validation_active:
        lines += [
            "",
            "> **Warning:** Policy validation was skipped — no entitlement model provided.",
            "> Provide `--entitlement-model` to enable governance filtering.",
        ]

    return "\n".join(lines)


def _render_shared_package(package: dict[str, Any]) -> str:
    """Render a shared package definition.

    The rationale is the primary information — it tells the reviewer which
    cohorts share these groups and why the package was proposed. The name
    is a placeholder; the reviewer assigns a meaningful name when creating
    the package in Entra Entitlement Management.
    """
    is_corporate = package["system_identifier"] == "AP_Corporate_Standard"

    lines = [
        f"## {package['system_identifier']}",
        "",
    ]

    if is_corporate:
        lines += [
            "**Corporate Standard**  ",
            "Baseline entitlements shared across the entire tenant. "
            "Create this package first — all departmental packages inherit from it.",
        ]
    else:
        lines += [
            f"**{package['display_name']}**  ",
            "Rename this package to reflect its business purpose when creating "
            "it in Entra Entitlement Management.",
        ]

    lines += [
        "",
        f"**Why this was proposed:** {package['rationale']}",
        "",
        "**Add these groups:**",
        "",
    ]

    for e in package.get("recommended_entitlements", []):
        lines.append(f"✓ `{e['display_name']}`")

    consumed_by = package.get("consumed_by", [])
    if consumed_by:
        lines += ["", "**Referenced by:**", ""]
        for pkg_id in consumed_by:
            lines.append(f"• `{pkg_id}`")

    return "\n".join(lines)


def _render_package(package: dict[str, Any]) -> str:
    """Render a single cohort package as a straight implementation definition."""
    dept      = package["cohort"]["department"]
    emp_type  = package["cohort"]["employment_type"]
    system_id = package["system_identifier"]

    direct       = package.get("direct_entitlements", [])
    inherited    = package.get("inherited_entitlements", [])
    not_included = package.get("not_included", [])
    violations   = package.get("policy_violations", [])

    lines = [
        f"## {system_id}",
        "",
        f"**{dept} {emp_type} Standard**  ",
        f"Peer group: {package['cohort_size']} {emp_type.lower()}s in {dept}",
        "",
    ]

    if not direct and not inherited:
        if violations:
            lines += ["No groups recommended.", "See Policy Violations section below."]
        else:
            lines.append("No groups recommended for this cohort.")
        return "\n".join(lines)

    if not direct and inherited:
        lines += [
            "No direct entitlements are recommended.",
            "This cohort is fully covered by the shared packages above.",
            "",
        ]

    high_confidence = [e for e in direct if e.get("confidence") == "CORE"]
    if high_confidence:
        lines += ["**Add these groups:**", ""]
        for e in high_confidence:
            lines.append(f"✓ `{e['display_name']}`")
        lines.append("")

    needs_review = [e for e in direct if e.get("confidence") == "COMMON"]
    if needs_review:
        lines += ["**Confirm with business owner before adding:**", ""]
        for e in needs_review:
            pct = f"{e['frequency'] * 100:.0f}%"
            lines.append(f"• `{e['display_name']}` — present in {pct} of peers")
        lines.append("")

    if inherited:
        providers: dict[str, list[str]] = {}
        for e in inherited:
            provider = e.get("provided_by", "Shared package")
            providers.setdefault(provider, []).append(e["display_name"])
        lines += ["**Inherited from:**", ""]
        for provider, names in providers.items():
            lines.append(f"`{provider}`")
            for name in names:
                lines.append(f"↳ `{name}`")
        lines.append("")

    if not_included:
        lines += ["**Not included:**", ""]
        for e in not_included:
            lines.append(f"✗ `{e['display_name']}` — {e['reason']}")
        lines.append("")

    return "\n".join(lines)


def _render_policy_violations(
    all_violations: list[tuple[dict[str, Any], dict[str, Any]]],
) -> str:
    """Render policy violations as audit findings."""
    lines = [
        "## Policy Violations",
        "",
        "The following entitlements conflict with your governance policy. "
        "Verify whether each assignment is intentional before taking action.",
        "",
    ]

    for cohort, v in all_violations:
        dept     = cohort["department"]
        emp_type = cohort["employment_type"]
        pct      = f"{v['frequency'] * 100:.0f}%"

        lines += [
            f"### {dept} {emp_type}",
            "",
            f"**Entitlement:** `{v['display_name']}`  ",
            f"**Affected users:** {v['absolute_count']} ({pct} of this cohort)  ",
            "",
            "**Finding**  ",
            f"{v['message'].split('. Frequency')[0]}.",
            "",
            "**Recommended action**  ",
            f"Verify whether this assignment is intentional. "
            f"If not, remove `{v['display_name']}` from {emp_type.lower()}s in {dept}. "
            "Otherwise update the entitlement model to permit it.",
            "",
        ]

    return "\n".join(lines)


def _render_subrole_opportunities(
    all_sub_roles: list[tuple[dict[str, Any], dict[str, Any]]],
) -> str:
    """Render sub-role opportunities as dedicated package proposals."""
    lines = [
        "## Optional Sub-Packages",
        "",
        "These entitlements are held by a consistent subset of users within "
        "a larger cohort. Consider creating dedicated packages rather than "
        "including them in the standard department package.",
        "",
    ]

    for cohort, s in all_sub_roles:
        dept     = cohort["department"]
        emp_type = cohort["employment_type"]
        pct      = f"{s['frequency'] * 100:.0f}%"

        lines += [
            f"### {s['suggested_package_identifier']}",
            "",
            f"**{s['suggested_package_display_name']}**  ",
            f"**Add:** `{s['display_name']}`  ",
            f"**Why:** {pct} of {dept} {emp_type.lower()}s ({s['absolute_count']} users) "
            "consistently hold this group, suggesting a distinct sub-team.",
            "",
        ]

    return "\n".join(lines)


def _render_exclusions(
    privileged_resources: list[dict[str, Any]],
    skipped_cohort_resources: list[dict[str, Any]],
    specialist_resources: list[dict[str, Any]],
    legacy_resources: list[dict[str, Any]],
    low_adoption_resources: list[dict[str, Any]],
    min_cohort_size: int = 2,
) -> str:
    """Render the five-category exclusion section.

    Each category answers a different question about why a group was
    not included in a standard access package. The order here matches
    the priority order adoption_scanner uses to classify groups: a group
    that is both privileged and low-adoption is reported as privileged,
    because that is the more important fact for a reviewer to act on.
    """
    has_content = any([
        privileged_resources, skipped_cohort_resources,
        specialist_resources, legacy_resources, low_adoption_resources,
    ])
    if not has_content:
        return ""

    lines = [
        "## Resources Excluded from Standard Packages",
        "",
        "The following groups were not included in any standard access package.",
        "",
    ]

    # Section numbers are computed from a running counter rather than
    # hardcoded literals, so the numbering stays sequential (1, 2, 3...)
    # even when one or more categories are empty and their section is
    # omitted entirely. Five categories does not mean five headings
    # every run — only the categories with actual content get a heading.
    section_number = 1

    if privileged_resources:
        lines += [f"### {section_number}. Privileged Resources", ""]
        section_number += 1
        lines.append(
            "These groups require elevated access management. "
            "Do not include them in standard packages."
        )
        lines.append("")
        for r in privileged_resources:
            lines += [
                f"**{r['display_name']}**  ",
                f"Reason: {r['reason']}",
                "",
            ]

    if skipped_cohort_resources:
        lines += [f"### {section_number}. Skipped Cohort Resources", ""]
        section_number += 1
        lines.append(
            f"These groups are held only by members of cohorts that were skipped "
            f"because they had fewer than {min_cohort_size} users."
        )
        lines.append("")
        for r in skipped_cohort_resources:
            lines += [f"**{r['display_name']}**  "]
            for sc in r.get("skipped_cohorts", []):
                lines.append(
                    f"Held by: {sc['cohort']} ({sc['size']} user(s), "
                    f"below minimum cohort size of {min_cohort_size})"
                )
            lines.append("")

    if specialist_resources:
        lines += [f"### {section_number}. Specialist Resources", ""]
        section_number += 1
        lines.append(
            "These groups are held consistently by a subset of a cohort. "
            "Create dedicated packages rather than including them in the "
            "standard department package."
        )
        lines.append("")
        for r in specialist_resources:
            pct = f"{r['frequency'] * 100:.0f}%"
            lines += [
                f"**{r['display_name']}**  ",
                f"Frequency: {pct} of {r['source_cohort']} ({r['absolute_count']} users)  ",
                f"Recommendation: Create `{r['suggested_package_identifier']}`",
                "",
            ]

    if legacy_resources:
        lines += [f"### {section_number}. Legacy Resources", ""]
        section_number += 1
        lines.append(
            "These groups follow a naming pattern that suggests an older or "
            "deprecated resource — a year stamp, or an explicit legacy or "
            "deprecated marker. Review whether the group is still required."
        )
        lines.append("")
        for r in legacy_resources:
            pct   = f"{r['adoption_pct'] * 100:.1f}%"
            depts = ", ".join(r["departments"]) if r["departments"] else "unknown"
            lines += [
                f"**{r['display_name']}**  ",
                f"Holders: {r['total_holders']} ({pct} tenant-wide) | Departments: {depts}",
                "",
            ]

    if low_adoption_resources:
        lines += [f"### {section_number}. Low Adoption Resources", ""]
        section_number += 1
        lines.append(
            "These groups have insufficient tenant-wide adoption to justify a "
            "standard package recommendation, and do not match a known legacy "
            "naming pattern, a specialist sub-team signal, or a privileged "
            "group. They may still warrant review — a low-adoption group can "
            "be a genuine niche entitlement, a provisioning error, or simply "
            "named in a way this engine did not recognise as legacy."
        )
        lines.append("")
        for r in low_adoption_resources:
            pct   = f"{r['adoption_pct'] * 100:.1f}%"
            depts = ", ".join(r["departments"]) if r["departments"] else "unknown"
            lines += [
                f"**{r['display_name']}**  ",
                f"Holders: {r['total_holders']} ({pct} tenant-wide) | Departments: {depts}",
                "",
            ]

    return "\n".join(lines)


def _render_deployment_checklist(
    candidate_packages: list[dict[str, Any]],
    shared_packages: list[dict[str, Any]],
    all_violations: list[tuple[dict[str, Any], dict[str, Any]]],
    all_sub_roles: list[tuple[dict[str, Any], dict[str, Any]]],
    review_count: int = 0,
) -> str:
    """Render a deployment checklist — the actionable final step."""
    lines = [
        "## Deployment Checklist",
        "",
        "Complete these steps in order.",
        "",
    ]

    for sp in shared_packages:
        lines.append(f"☐ Create `{sp['system_identifier']}`")

    for package in candidate_packages:
        has_content = (
            package.get("direct_entitlements") or
            package.get("inherited_entitlements")
        )
        if has_content:
            lines.append(f"☐ Create `{package['system_identifier']}`")

    if review_count:
        lines.append(
            f"☐ Review {review_count} entitlement(s) with business owners before publishing"
        )

    if all_violations:
        lines.append(
            f"☐ Investigate {len(all_violations)} policy violation(s) — "
            "see Policy Violations section"
        )

    for _, s in all_sub_roles:
        lines.append(
            f"☐ Consider creating `{s['suggested_package_identifier']}` (optional)"
        )

    return "\n".join(lines)


def _render_technical_appendix(
    skipped_cohorts: list[dict[str, Any]],
    thresholds: dict[str, Any] | None,
) -> str:
    """Render the technical appendix."""
    lines = ["## Technical Appendix", ""]

    if thresholds:
        core_pct   = f"{thresholds.get('core', 0.80) * 100:.0f}%"
        common_pct = f"{thresholds.get('common', 0.50) * 100:.0f}%"
        min_count  = thresholds.get("min_absolute_count", 3)
        min_cohort = thresholds.get("min_cohort_size", 2)
        adopt_pct  = f"{thresholds.get('adoption', 0.10) * 100:.0f}%"

        lines += [
            "### Scoring Configuration",
            "",
            "| Setting | Value | Meaning |",
            "|---|---|---|",
            f"| High confidence threshold | ≥ {core_pct} | Included directly |",
            f"| Review threshold | ≥ {common_pct} | Requires business owner confirmation |",
            f"| Minimum holders | {min_count} | Minimum users for any recommendation |",
            f"| Minimum cohort size | {min_cohort} | Cohorts smaller than this are skipped |",
            f"| Adoption threshold | < {adopt_pct} | Groups below this are not recommended |",
            "",
        ]

    if skipped_cohorts:
        lines += [
            "### Skipped Cohorts",
            "",
            "These cohorts had too few members to produce reliable recommendations.",
            "",
            "| Cohort | Size |",
            "|---|---|",
        ]
        for s in skipped_cohorts:
            dept     = s["cohort"]["department"]
            emp_type = s["cohort"]["employment_type"]
            lines.append(f"| {dept} · {emp_type} | {s['size']} |")
        lines.append("")

    lines += [
        "### Known Limitations",
        "",
        "Policy violations are only detected within valid cohorts. Groups held "
        "by members of skipped cohorts are not evaluated against the entitlement "
        "model. Lower `--min-cohort-size` to include smaller cohorts in policy evaluation.",
        "",
        "### Deferred Resource Types",
        "",
        "| Type | Prerequisite |",
        "|---|---|",
        "| App roles | App registrations with defined roles in tenant |",
        "| Enterprise apps | Application provisioning setup |",
        "| Azure roles | ARM subscription access |",
    ]

    return "\n".join(lines)