"""
privilege_classifier.py — Step 5: Privilege classification.

Examines every CORE and COMMON scored entitlement and determines whether
it is privileged. A group is classified as privileged if either condition
is true:
    (a) isAssignableToRole is True in the snapshot — meaning the group
        can be used to assign Entra ID directory roles.
    (b) The group display name matches one of the privileged group patterns
        defined in the entitlement model (Rules.json).

Privileged groups are never included in standard access package recommendations.
They are returned as excluded_privileged records with a clear detection reason
so the caller can surface them in the report as a dedicated section.

Excluded privileged dict shape
-------------------------------
{
    "display_name":  str,
    "resource_id":   str,
    "frequency":     float,
    "absolute_count": int,
    "confidence":    str,
    "reason":        str   — why it was classified as privileged
}
"""

from __future__ import annotations
import fnmatch
from typing import Any


def classify(
    scored_entitlements: list[dict[str, Any]],
    groups_index: dict[str, dict[str, Any]],
    entitlement_model: dict[str, Any] | None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Split scored entitlements into clean candidates and excluded privileged records.

    Iterates every CORE and COMMON entitlement. Each one is checked for
    privilege via isAssignableToRole first, then pattern matching against
    the entitlement model. Privileged entries are removed from the candidate
    list and returned as excluded_privileged records with a detection reason.

    Parameters
    ----------
    scored_entitlements:
        CORE and COMMON entries from frequency_scorer.
    groups_index:
        Mapping of groupId to group metadata. Used to read isAssignableToRole.
    entitlement_model:
        Parsed entitlementModel section from Rules.json, or None if not
        provided. When None, only isAssignableToRole is used for detection.

    Returns (clean_candidates, excluded_privileged).
    """
    privileged_patterns = get_privileged_patterns(entitlement_model)

    clean_candidates: list[dict[str, Any]] = []
    excluded_privileged: list[dict[str, Any]] = []

    for entry in scored_entitlements:
        group_id     = entry["resource_id"]
        display_name = entry["display_name"]
        group        = groups_index.get(group_id, {})

        detection_reason = detect_privilege_reason(
            display_name, group, privileged_patterns
        )

        if detection_reason:
            entry["privileged"] = True
            excluded_privileged.append(_build_excluded_record(entry, detection_reason))
        else:
            clean_candidates.append(entry)

    return clean_candidates, excluded_privileged


def detect_privilege_reason(
    display_name: str,
    group: dict[str, Any],
    privileged_patterns: list[str],
) -> str | None:
    """Return the detection reason if the group is privileged, or None if not.

    Checks isAssignableToRole first — that is a hard structural signal from
    Entra. Pattern matching is the fallback for groups that follow a privileged
    naming convention but may not have the flag set.

    Public (no leading underscore) because adoption_scanner.py reuses this
    same check directly. privilege_classifier only evaluates entries that
    already cleared the CORE/COMMON frequency bar, so a privileged group
    with genuinely low cohort frequency never reaches classify() at all —
    adoption_scanner needs to run this same detection independently on
    every group in the tenant, not just the ones frequency_scorer promoted.
    """
    if group.get("isAssignableToRole", False):
        return "Assignable to an Azure AD directory role."

    for pattern in privileged_patterns:
        if fnmatch.fnmatch(display_name, pattern):
            return f"Matches privileged group naming pattern: {pattern}"

    return None


def get_privileged_patterns(entitlement_model: dict[str, Any] | None) -> list[str]:
    """Extract privileged group name patterns from the entitlement model.

    Returns an empty list when no model is provided — detection then falls
    back to isAssignableToRole only.

    Public (no leading underscore) because adoption_scanner.py reuses this
    alongside detect_privilege_reason.
    """
    if entitlement_model is None:
        return []
    return entitlement_model.get("privilegedGroupPatterns", [])


def _build_excluded_record(
    entry: dict[str, Any],
    reason: str,
) -> dict[str, Any]:
    """Build an excluded privileged record from a scored entry."""
    return {
        "display_name":   entry["display_name"],
        "resource_id":    entry["resource_id"],
        "frequency":      entry["frequency"],
        "absolute_count": entry["absolute_count"],
        "confidence":     entry["confidence"],
        "reason":         reason,
    }