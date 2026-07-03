"""
subrole_detector.py — Step 4: Sub-role discovery from SPECIALIST signals.

SPECIALIST entitlements are groups held by a consistent, non-trivial subset
of a cohort, at a frequency too low to be a baseline entitlement (below
common_threshold) but too high and too well-attested to be noise (above
specialist_threshold, and already past the min_absolute_count floor).
Rather than discarding these, this module treats them as evidence of a
real sub-team existing inside the parent cohort.

Example: GRP_Cyber_SOC is held by 4 of 11 Cybersecurity employees (36%).
Those 4 people are likely a SOC sub-team within Cybersecurity. The right
answer is not to include GRP_Cyber_SOC in the Cybersecurity Employee
Standard package — it is to suggest a dedicated AP_Cybersecurity_SOC
package for that sub-team.

This module converts SPECIALIST scored entries into candidate sub-role
package suggestions that are surfaced in the output for human review.

Why min_absolute_count already protects against false positives
-------------------------------------------------------------------
frequency_scorer applies min_absolute_count as a noise filter before any
tier is assigned — a group held by fewer than min_absolute_count people
(default 3) is OUTLIER regardless of frequency. This means a tenant-wide
group like GRP_All_Staff, held by both members of a 2-person cohort at
100% frequency, never reaches SPECIALIST: 2 holders fails the noise floor
and the group is correctly classified as OUTLIER before frequency is even
considered. This module does not need its own filtering logic on top of
that — every entry it receives has already cleared min_absolute_count and
genuinely represents a non-trivial, consistently-held entitlement.

Suggested package naming
------------------------
display_name:      "{Department} {GroupHint}"
system_identifier: "AP_{Department}_{GroupHint}"

GroupHint is derived from the group display name by stripping known
prefixes and department tokens, then taking the most meaningful segment.

Sub-role candidate dict shape
------------------------------
{
    "type":                           "SPECIALIST",
    "display_name":                   str,
    "resource_id":                    str,
    "frequency":                      float,
    "absolute_count":                 int,
    "suggested_package_display_name": str,
    "suggested_package_identifier":   str,
    "message":                        str
}
"""

from __future__ import annotations
import re
from typing import Any

# Prefixes commonly added to group names in Entra / Active Directory tenants.
# These are stripped before deriving a readable package name hint.
GROUP_NAME_PREFIXES = ["GRP_", "SG_", "SEC_", "DL_", "AAD_", "AZ_"]


def detect(
    specialist_entries: list[dict[str, Any]],
    cohort: dict[str, Any],
) -> list[dict[str, Any]]:
    """Convert SPECIALIST scored entries into sub-role candidate records.

    Each entry gets a suggested package display name and system identifier
    derived from the group name and the parent cohort's department.

    Parameters
    ----------
    specialist_entries:
        Entitlements scored as SPECIALIST by frequency_scorer.
    cohort:
        The parent cohort dict — supplies department for name generation.

    Returns a list of sub-role candidate dicts ready for output.
    """
    department = cohort["department"]
    candidates: list[dict[str, Any]] = []

    for entry in specialist_entries:
        group_hint = _derive_group_hint(entry["display_name"], department)
        package_display_name = f"{department} {group_hint}"
        package_identifier = f"AP_{department}_{group_hint}"

        candidates.append({
            "type":                           "SPECIALIST",
            "display_name":                   entry["display_name"],
            "resource_id":                    entry["resource_id"],
            "frequency":                      entry["frequency"],
            "absolute_count":                 entry["absolute_count"],
            "suggested_package_display_name": package_display_name,
            "suggested_package_identifier":   package_identifier,
            "message": (
                f"Held by {entry['absolute_count']} of {len(cohort['members'])} "
                f"members ({entry['frequency'] * 100:.1f}%) in the {department} "
                f"cohort — a consistent subset, not a tenant-wide baseline. "
                f"Likely a real sub-team. "
                f"Consider a dedicated access package: {package_identifier}."
            ),
        })

    return candidates


def _derive_group_hint(display_name: str, department: str) -> str:
    """Derive a short readable hint from a group display name.

    Strips known prefixes, then strips the department token if present,
    then returns the first meaningful remaining segment in title case.

    Examples:
        GRP_IT_Ops        (dept=IT)      → Ops
        GRP_Finance_Payroll (dept=Finance) → Payroll
        SG_HR_Benefits    (dept=HR)      → Benefits
        Payroll-Team      (dept=Finance) → Payroll
    """
    name = display_name

    # Strip known group name prefixes
    for prefix in GROUP_NAME_PREFIXES:
        if name.upper().startswith(prefix.upper()):
            name = name[len(prefix):]
            break

    # Strip the department token from the front if present
    # e.g. IT_Ops with dept=IT → Ops
    dept_prefix = department + "_"
    if name.upper().startswith(dept_prefix.upper()):
        name = name[len(dept_prefix):]

    # Split on underscores or hyphens and take the first non-empty segment
    segments = re.split(r"[_\-]", name)
    segments = [s.strip() for s in segments if s.strip()]

    if not segments:
        return display_name.replace(" ", "")

    return segments[0].title()