"""
build_cohorts.py — Step 2: Build peer cohorts from the identity snapshot.

A peer cohort is a group of users who share the same department and
employment type. These two attributes are the only cohort keys — manager
tier and other attributes are intentionally excluded because they are
entitlement outcomes, not identity attributes.

Cohorts below min_cohort_size are discarded and reported in skipped_cohorts
so the output is transparent about what was dropped and why.

Cohort dict shape
-----------------
{
    "department":   str,
    "employeeType": str,
    "members":      [ user_dict, ... ]
}

SkippedCohort dict shape
------------------------
{
    "cohort": { "department": str, "employment_type": str },
    "reason": "cohort_too_small",
    "size":   int
}
"""

from __future__ import annotations
from collections import defaultdict
from typing import Any


def build(
    users: list[dict[str, Any]],
    min_cohort_size: int = 2,
    department_filter: str | None = None,
    employment_type_filter: str | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Group users into (department, employeeType) cohorts.

    Users with a blank department or blank employeeType are skipped —
    they cannot be assigned to a cohort without both attributes present.

    When department_filter or employment_type_filter are provided, only
    cohorts matching those values are returned. This supports targeted
    runs without re-pulling the full snapshot.

    Returns (cohorts, skipped_cohorts).
    """
    # Group users by (department, employeeType) key
    buckets: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)

    for user in users:
        dept = user.get("department", "").strip()
        emp_type = user.get("employeeType", "").strip()

        # Skip users missing either cohort key — they cannot be analysed
        if not dept or not emp_type:
            continue

        # Apply optional filters before bucketing
        if department_filter and dept != department_filter:
            continue
        if employment_type_filter and emp_type != employment_type_filter:
            continue

        buckets[(dept, emp_type)].append(user)

    cohorts: list[dict[str, Any]] = []
    skipped_cohorts: list[dict[str, Any]] = []

    for (dept, emp_type), members in sorted(buckets.items()):
        if len(members) < min_cohort_size:
            # Cohort is too small to produce meaningful frequency signals
            skipped_cohorts.append({
                "cohort": {
                    "department": dept,
                    "employment_type": emp_type,
                },
                "reason": "cohort_too_small",
                "size": len(members),
            })
            continue

        cohorts.append({
            "department": dept,
            "employeeType": emp_type,
            "members": members,
        })

    return cohorts, skipped_cohorts