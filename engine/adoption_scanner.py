"""
adoption_scanner.py — Tenant-wide exclusion classification pass.

This module answers a different question from the cohort scorer:
    "For every group not recommended in a standard package, why not —
     and which of several possible reasons actually applies?"

It operates on the raw snapshot — every group, every user — so groups
held only by skipped-cohort members are still considered, not just the
ones that survived cohort scoring.

Design: observe first, classify second
---------------------------------------
A group can be privileged AND have low tenant adoption AND belong to a
skipped cohort all at once. Picking the wrong one to report first hides
the most important fact. So this module computes every relevant signal
for a group before deciding what to call it, then classifies using a
fixed priority order — the first matching category wins:

    1. Privileged          — isAssignableToRole or pattern match.
                              privilege_classifier only evaluates groups
                              that already cleared the CORE/COMMON frequency
                              bar in their cohort, so a privileged group held
                              by very few people (e.g. 2 of 18 Finance
                              employees hold Finance Admin) never reaches
                              that check. This module re-runs the same
                              detection independently against every group
                              in the tenant so low-frequency privileged
                              groups are still caught.
    2. Skipped cohort       — every holder belongs to a cohort that was
                              too small to score
    3. Specialist           — SPECIALIST signal already surfaced as
                              a sub-role candidate elsewhere in the pipeline
    4. Legacy                — matches a known legacy naming pattern
                              (year-stamped, "deprecated", "old", "legacy")
    5. Low adoption          — below adoption_threshold tenant-wide and
                              none of the above applied; the fallback,
                              not the default

Each category answers a different question about why a group was not
included in a standard access package. Low adoption is deliberately the
last resort, not the first check — it is what is left over once every
more specific explanation has been ruled out.
"""

from __future__ import annotations
import fnmatch
import re
from collections import defaultdict
from typing import Any

from engine.privilege_classifier import detect_privilege_reason, get_privileged_patterns

# Naming patterns that suggest a group is a legacy holdover rather than
# a genuinely low-adoption current resource. Checked against the group's
# display name. Year-stamped names (e.g. _2018, _2020) and explicit
# legacy/deprecated/old markers are the strongest signals available
# from a name alone without tenant-specific context.
LEGACY_NAME_PATTERNS = [
    "*Legacy*",
    "*Deprecated*",
    "*Old*",
    "*_19[0-9][0-9]*",
    "*_20[0-2][0-9]*",
]


def scan(
    users: list[dict[str, Any]],
    groups: list[dict[str, Any]],
    members: list[dict[str, Any]],
    candidate_packages: list[dict[str, Any]],
    shared_packages: list[dict[str, Any]],
    skipped_cohorts: list[dict[str, Any]],
    all_privileged_excluded: list[dict[str, Any]],
    entitlement_model: dict[str, Any] | None,
    adoption_threshold: float = 0.10,
) -> dict[str, list[dict[str, Any]]]:
    """Classify every group not in a standard package recommendation.

    Parameters
    ----------
    users:
        Full user list from the collector.
    groups:
        Full group list from the collector.
    members:
        Full membership list from the collector.
    candidate_packages:
        Per-cohort package dicts after the full pipeline has run.
    shared_packages:
        Shared package dicts from overlap_detector.
    skipped_cohorts:
        Cohorts discarded for being below min_cohort_size.
    all_privileged_excluded:
        Deduplicated list of excluded privileged records collected
        across all cohorts in CatalogRecommend.py. Already carries a
        detection reason from privilege_classifier. This module adds
        to this list any privileged group that classify() never saw
        because it did not clear the CORE/COMMON frequency bar.
    entitlement_model:
        Parsed entitlementModel section from Rules.json, or None.
        Used to independently re-check every tenant-wide group for
        privilege, the same way privilege_classifier does, so a
        privileged group with low cohort frequency is still caught.
    adoption_threshold:
        Groups below this tenant-wide adoption rate land in
        low_adoption_resources if no higher-priority category claims them.

    Returns a dict with five keys:
        privileged_resources
        skipped_cohort_resources
        specialist_resources
        legacy_resources
        low_adoption_resources
    """
    total_users = len(users)
    if total_users == 0:
        return _empty_result()

    user_index: dict[str, dict[str, Any]] = {u["id"]: u for u in users}
    groups_index: dict[str, dict[str, Any]] = {g["id"]: g for g in groups}

    observations = _build_observations(
        users=users,
        groups=groups,
        members=members,
        user_index=user_index,
        groups_index=groups_index,
        total_users=total_users,
        candidate_packages=candidate_packages,
        shared_packages=shared_packages,
        skipped_cohorts=skipped_cohorts,
        all_privileged_excluded=all_privileged_excluded,
        adoption_threshold=adoption_threshold,
    )

    specialist_resources = _build_specialist_resources(candidate_packages)

    # Independently re-check every tenant-wide group for privilege using the
    # same detection logic privilege_classifier uses. privilege_classifier
    # only sees groups that already cleared the CORE/COMMON frequency bar
    # in some cohort, so a privileged group with low cohort frequency
    # (e.g. 2 of 18 Finance employees hold Finance Admin) never reaches it.
    # Without this second pass that group would be mis-reported as merely
    # low-adoption, hiding the more important fact that it is privileged.
    all_privileged = _merge_with_independent_privilege_check(
        observations=observations,
        groups_index=groups_index,
        all_privileged_excluded=all_privileged_excluded,
        entitlement_model=entitlement_model,
    )

    privileged_ids = {r["resource_id"] for r in all_privileged}
    specialist_ids = {s["resource_id"] for s in specialist_resources}

    skipped_cohort_resources: list[dict[str, Any]] = []
    demoted_specialist_resources: list[dict[str, Any]] = []
    legacy_resources: list[dict[str, Any]] = []
    low_adoption_resources: list[dict[str, Any]] = []

    for obs in observations:
        group_id = obs["resource_id"]

        # Already accounted for elsewhere — recommended in a standard
        # package, or already classified as privileged. Privileged is
        # reported from its own authoritative list above, not rebuilt
        # here, so it is the only category skipped before the priority
        # chain below runs.
        if obs["recommended"] or group_id in privileged_ids:
            continue

        # Priority order, exactly as the classification spec defines it:
        #   privileged (handled above) > skipped_cohort > specialist >
        #   legacy_name > low_adoption (the fallback, not the default).
        #
        # specialist is checked here — AFTER skipped_cohort, not tied
        # with privileged — so a group that is both a genuine specialist
        # signal AND held only by a skipped cohort's members is reported
        # as Skipped Cohort Resource, the more specific and more honest
        # explanation: there isn't enough data from a skipped cohort to
        # trust a specialist-team conclusion either.
        if obs["skipped_cohort"]:
            skipped_cohort_resources.append(_to_skipped_cohort_record(obs))
            continue

        if group_id in specialist_ids:
            # Already fully built in specialist_resources above — this
            # branch exists only so skipped_cohort can correctly outrank
            # it per the priority order. No record built here.
            continue

        if obs["legacy_name"]:
            legacy_resources.append(_to_legacy_record(obs))
            continue

        if obs["adoption_pct"] < adoption_threshold:
            low_adoption_resources.append(_to_low_adoption_record(obs))

    # specialist_resources was built before this loop ran, so any group
    # that the loop above demoted to skipped_cohort needs to be pulled
    # back out of specialist_resources — it lost the priority contest.
    skipped_cohort_ids_final = {r["resource_id"] for r in skipped_cohort_resources}
    specialist_resources = [
        s for s in specialist_resources
        if s["resource_id"] not in skipped_cohort_ids_final
    ]

    all_privileged.sort(key=lambda e: e["display_name"])
    skipped_cohort_resources.sort(key=lambda e: e["display_name"])
    legacy_resources.sort(key=lambda e: e["display_name"])
    low_adoption_resources.sort(key=lambda e: e["adoption_pct"])
    specialist_resources.sort(key=lambda e: e["display_name"])

    return {
        "privileged_resources":     all_privileged,
        "skipped_cohort_resources": skipped_cohort_resources,
        "specialist_resources":     specialist_resources,
        "legacy_resources":         legacy_resources,
        "low_adoption_resources":   low_adoption_resources,
    }


def _merge_with_independent_privilege_check(
    observations: list[dict[str, Any]],
    groups_index: dict[str, dict[str, Any]],
    all_privileged_excluded: list[dict[str, Any]],
    entitlement_model: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    """Re-run privilege detection against every tenant-wide group, not just
    the ones that already reached privilege_classifier via cohort scoring.

    Starts from the upstream list (already has correct frequency/confidence
    context from the cohorts that did score it) and adds any group the
    upstream pass missed, with whatever adoption-scan-level context is
    available for it instead.
    """
    already_known_ids = {r["resource_id"] for r in all_privileged_excluded}
    privileged_patterns = get_privileged_patterns(entitlement_model)

    merged = list(all_privileged_excluded)

    for obs in observations:
        group_id = obs["resource_id"]
        if group_id in already_known_ids or obs["recommended"]:
            continue

        group = groups_index.get(group_id, {})
        reason = detect_privilege_reason(obs["display_name"], group, privileged_patterns)
        if reason is None:
            continue

        merged.append({
            "display_name":   obs["display_name"],
            "resource_id":    group_id,
            "frequency":      None,
            "absolute_count": obs["total_holders"],
            "confidence":     None,
            "reason":         reason,
        })

    return merged


def _build_observations(
    users: list[dict[str, Any]],
    groups: list[dict[str, Any]],
    members: list[dict[str, Any]],
    user_index: dict[str, dict[str, Any]],
    groups_index: dict[str, dict[str, Any]],
    total_users: int,
    candidate_packages: list[dict[str, Any]],
    shared_packages: list[dict[str, Any]],
    skipped_cohorts: list[dict[str, Any]],
    all_privileged_excluded: list[dict[str, Any]],
    adoption_threshold: float,
) -> list[dict[str, Any]]:
    """Compute the full observation set for every group with at least one holder.

    This is the "facts before conclusions" step. Every signal needed by
    any classification rule is computed once here, so the classification
    loop in scan() only has to read flags, not recompute anything.
    """
    # Aggregate holder stats per group from the raw members list
    group_holders: dict[str, set[str]] = defaultdict(set)
    group_departments: dict[str, set[str]] = defaultdict(set)
    group_employment_types: dict[str, set[str]] = defaultdict(set)

    for m in members:
        group_id = m["groupId"]
        user_id  = m["userId"]
        user     = user_index.get(user_id)
        if not user:
            continue
        group_holders[group_id].add(user_id)
        dept     = user.get("department", "").strip()
        emp_type = user.get("employeeType", "").strip()
        if dept:
            group_departments[group_id].add(dept)
        if emp_type:
            group_employment_types[group_id].add(emp_type)

    # Build the set of user IDs belonging to skipped cohorts, and a
    # lookup so a group's skipped-cohort holders can be traced back to
    # which specific cohort(s) they belong to.
    skipped_cohort_members: set[str] = set()
    skipped_cohort_lookup: dict[tuple[str, str], dict[str, Any]] = {}
    for sc in skipped_cohorts:
        dept     = sc["cohort"]["department"]
        emp_type = sc["cohort"]["employment_type"]
        skipped_cohort_lookup[(dept, emp_type)] = sc
        for u in users:
            if u.get("department") == dept and u.get("employeeType") == emp_type:
                skipped_cohort_members.add(u["id"])

    recommended_ids = _collect_recommended_ids(candidate_packages, shared_packages)
    privileged_ids  = {r["resource_id"] for r in all_privileged_excluded}

    observations: list[dict[str, Any]] = []

    for group_id, holders in group_holders.items():
        group        = groups_index.get(group_id, {})
        display_name = group.get("displayName", group_id)
        adoption_pct = len(holders) / total_users

        is_skipped_cohort = bool(holders) and holders.issubset(skipped_cohort_members)

        relevant_skipped: list[dict[str, Any]] = []
        if is_skipped_cohort:
            for (dept, emp_type), sc in skipped_cohort_lookup.items():
                cohort_members = {
                    u["id"] for u in users
                    if u.get("department") == dept and u.get("employeeType") == emp_type
                }
                if cohort_members & holders:
                    relevant_skipped.append({
                        "cohort": f"{dept} · {emp_type}",
                        "size":   sc["size"],
                    })

        observations.append({
            "resource_id":      group_id,
            "display_name":     display_name,
            "total_holders":    len(holders),
            "adoption_pct":     round(adoption_pct, 4),
            "departments":      sorted(group_departments[group_id]),
            "employment_types": sorted(group_employment_types[group_id]),
            "recommended":      group_id in recommended_ids,
            "privileged":       group_id in privileged_ids,
            "skipped_cohort":   is_skipped_cohort,
            "skipped_cohort_detail": relevant_skipped,
            "legacy_name":      _matches_legacy_pattern(display_name),
        })

    return observations


def _matches_legacy_pattern(display_name: str) -> bool:
    """Return True if a group's display name matches a known legacy naming pattern.

    Catches explicit markers (Legacy, Deprecated, Old) and year-stamped
    names (e.g. GRP_Office365_2018) without requiring tenant-specific
    configuration. This is a name-based heuristic, not a governance
    judgement — a tenant's real entitlement model may classify
    differently, and this check only informs report framing.
    """
    for pattern in LEGACY_NAME_PATTERNS:
        if fnmatch.fnmatch(display_name, pattern):
            return True
    # fnmatch's [0-9] character classes don't combine with case-insensitive
    # matching the way the word patterns do, so fall back to a direct
    # regex check for the year-stamp case to be safe across platforms.
    if re.search(r"_(19|20)\d{2}\b", display_name):
        return True
    return False


def _build_specialist_resources(
    candidate_packages: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Build the specialist_resources list from sub_role_candidates.

    Deduplicates by resource_id across cohorts and carries forward the
    frequency evidence and suggested package name already computed by
    subrole_detector, so the reason a group is "specialist" rather than
    "low adoption" is visible in the same record.
    """
    seen: set[str] = set()
    specialist_resources: list[dict[str, Any]] = []

    for package in candidate_packages:
        for s in package.get("sub_role_candidates", []):
            if s["resource_id"] in seen:
                continue
            seen.add(s["resource_id"])
            specialist_resources.append({
                "display_name":                   s["display_name"],
                "resource_id":                    s["resource_id"],
                "frequency":                      s["frequency"],
                "absolute_count":                 s["absolute_count"],
                "suggested_package_identifier":   s["suggested_package_identifier"],
                "suggested_package_display_name": s["suggested_package_display_name"],
                "source_cohort": (
                    f"{package['cohort']['department']} "
                    f"{package['cohort']['employment_type']}"
                ),
            })

    return specialist_resources


def _to_skipped_cohort_record(obs: dict[str, Any]) -> dict[str, Any]:
    """Build a skipped_cohort_resources record from an observation."""
    return {
        "display_name":    obs["display_name"],
        "resource_id":     obs["resource_id"],
        "total_holders":   obs["total_holders"],
        "departments":     obs["departments"],
        "skipped_cohorts": obs["skipped_cohort_detail"],
    }


def _to_legacy_record(obs: dict[str, Any]) -> dict[str, Any]:
    """Build a legacy_resources record from an observation."""
    return {
        "display_name":   obs["display_name"],
        "resource_id":    obs["resource_id"],
        "total_holders":  obs["total_holders"],
        "adoption_pct":   obs["adoption_pct"],
        "departments":    obs["departments"],
    }


def _to_low_adoption_record(obs: dict[str, Any]) -> dict[str, Any]:
    """Build a low_adoption_resources record from an observation."""
    return {
        "display_name":      obs["display_name"],
        "resource_id":       obs["resource_id"],
        "total_holders":     obs["total_holders"],
        "adoption_pct":      obs["adoption_pct"],
        "departments":       obs["departments"],
        "employment_types":  obs["employment_types"],
    }


def _collect_recommended_ids(
    candidate_packages: list[dict[str, Any]],
    shared_packages: list[dict[str, Any]],
) -> set[str]:
    """Collect group IDs present in any standard package recommendation."""
    ids: set[str] = set()
    for package in candidate_packages:
        for e in package.get("direct_entitlements", []):
            ids.add(e["resource_id"])
    for sp in shared_packages:
        for e in sp.get("recommended_entitlements", []):
            ids.add(e["resource_id"])
    return ids


def _empty_result() -> dict[str, list]:
    return {
        "privileged_resources":     [],
        "skipped_cohort_resources": [],
        "specialist_resources":     [],
        "legacy_resources":         [],
        "low_adoption_resources":   [],
    }