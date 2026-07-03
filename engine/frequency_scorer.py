"""
frequency_scorer.py — Steps 2 & 3: Frequency scoring and confidence tier assignment.

For each cohort, this module looks at every group membership held by cohort
members and computes two numbers per group:
    - frequency:       what proportion of the cohort holds this group
    - absolute_count:  how many members actually hold it

These two numbers serve two separate, non-competing purposes:

    absolute_count is a noise filter, nothing more. Its only job is to
    discard assignments held by too few people to say anything meaningful
    about the cohort — a group held by 1 or 2 people, even at 100%
    frequency in a tiny cohort, is not a reliable signal. Below
    min_absolute_count, a group is OUTLIER regardless of its frequency.

    frequency is what actually determines the tier once a group clears
    the noise filter. A group held by 4 of 11 people (36%) is a real,
    consistent sub-team — the right answer is to surface it as a
    SPECIALIST candidate, not to discard it for "only" having 4 holders.
    Mixing the count into the tier boundary (the original design) made
    SPECIALIST mathematically unreachable in any cohort beyond about 5-6
    people, because a count high enough to look like a deliberate
    sub-team was also high enough to fail the same count check meant to
    let it through. Keeping count and frequency as two separate gates —
    filter, then classify — removes that conflict.

Confidence tier assignment
--------------------------
First: absolute_count < min_absolute_count -> OUTLIER (noise filter)
Then, by frequency alone:
    CORE        frequency >= core_threshold
    COMMON      frequency >= common_threshold
    SPECIALIST  frequency >= specialist_threshold
    OUTLIER     frequency below specialist_threshold

Scored entitlement dict shape
-----------------------------
{
    "resource_type":    "group",
    "display_name":     str,
    "resource_id":      str,
    "frequency":        float,
    "absolute_count":   int,
    "confidence":       "CORE" | "COMMON" | "SPECIALIST" | "OUTLIER",
    "privileged":       False,   # set to True later by privilege_classifier
    "policy_validated": None     # set by policy_filter after validation
}
"""

from __future__ import annotations
from typing import Any


def score(
    cohort: dict[str, Any],
    members_index: dict[str, list[str]],
    groups_index: dict[str, dict[str, Any]],
    core_threshold: float = 0.80,
    common_threshold: float = 0.50,
    specialist_threshold: float = 0.20,
    min_absolute_count: int = 3,
) -> list[dict[str, Any]]:
    """Score all group memberships for a single cohort.

    Iterates every member of the cohort, collects all groups they hold,
    computes frequency and absolute count per group, then assigns each
    group to a confidence tier.

    Groups that appear in groups_index but are not held by any cohort
    member are not included in the output — only groups with at least
    one holder are scored.

    Parameters
    ----------
    cohort:
        A single cohort dict from build_cohorts.build().
    members_index:
        Mapping of userId to list of groupIds held by that user.
        Built once in CatalogRecommend.py and passed in here.
    groups_index:
        Mapping of groupId to group metadata record.
        Used to resolve display names and resource IDs.
    core_threshold / common_threshold / specialist_threshold / min_absolute_count:
        Threshold values passed in from CLI args.

    Returns a list of scored entitlement dicts, one per group seen in
    this cohort, sorted by frequency descending.
    """
    cohort_members = cohort["members"]
    cohort_size = len(cohort_members)

    # Count how many cohort members hold each group
    holder_counts: dict[str, int] = {}
    for user in cohort_members:
        user_id = user["id"]
        for group_id in members_index.get(user_id, []):
            holder_counts[group_id] = holder_counts.get(group_id, 0) + 1

    scored: list[dict[str, Any]] = []
    for group_id, count in holder_counts.items():
        frequency = count / cohort_size
        group = groups_index.get(group_id, {})

        confidence = _assign_tier(
            frequency=frequency,
            absolute_count=count,
            core_threshold=core_threshold,
            common_threshold=common_threshold,
            specialist_threshold=specialist_threshold,
            min_absolute_count=min_absolute_count,
        )

        scored.append({
            "resource_type":    "group",
            "display_name":     group.get("displayName", group_id),
            "resource_id":      group_id,
            "frequency":        round(frequency, 4),
            "absolute_count":   count,
            "confidence":       confidence,
            "privileged":       False,
            "policy_validated": None,
        })

    # Sort by frequency descending so the strongest signals appear first
    scored.sort(key=lambda e: e["frequency"], reverse=True)
    return scored


def _assign_tier(
    frequency: float,
    absolute_count: int,
    core_threshold: float,
    common_threshold: float,
    specialist_threshold: float,
    min_absolute_count: int,
) -> str:
    """Assign a confidence tier to a single group based on its frequency and count.

    Two separate gates, applied in order:

    1. Noise filter (count only): a group held by fewer than
       min_absolute_count people is OUTLIER no matter how high its
       frequency is. This catches the case the original FREQUENCY_ONLY
       tier was meant for — e.g. 2 of 2 people (100% frequency) is not
       a meaningful signal, it is two people.

    2. Tier classification (frequency only, once the filter is passed):
       a group held by enough people to clear the noise floor is then
       classified purely by what fraction of the cohort holds it. This
       is what lets a real 4-of-11 (36%) sub-team register as
       SPECIALIST — it has already proven itself non-trivial by holder
       count, so frequency alone decides how prevalent it is.
    """
    if absolute_count < min_absolute_count:
        return "OUTLIER"

    if frequency >= core_threshold:
        return "CORE"
    if frequency >= common_threshold:
        return "COMMON"
    if frequency >= specialist_threshold:
        return "SPECIALIST"
    return "OUTLIER"