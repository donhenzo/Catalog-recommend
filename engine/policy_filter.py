"""
policy_filter.py — Step 5.5: Policy-aware filtering.

This is the step that separates governance-aware role mining from naive
frequency analysis. Every CORE and COMMON candidate that survived privilege
classification is checked against the entitlementModel in Rules.json.

The question this step answers: does this cohort's employeeType have
permission to hold this entitlement under current governance policy?

If the answer is no, the entitlement is rejected and surfaced as a
POLICY_VIOLATION. Critically, the frequency evidence is preserved in the
violation record — a high-frequency rejection is a governance signal that
the Validation Engine should be investigating. It is not quietly discarded.

When no entitlement model is provided this step is skipped entirely and
all candidates pass through unvalidated. The caller (CatalogRecommend.py)
is responsible for printing the warning in that case.

How rule matching works
-----------------------
Each rule in entitlementModel.rules has a groupPattern (glob-style) and a
list of permittedEmployeeTypes. A candidate is matched against rules in
order. The first matching rule wins. If no rule matches, the candidate
passes through — unmatched groups are not assumed to be restricted.

Policy violation dict shape
---------------------------
{
    "type":                       "POLICY_VIOLATION",
    "display_name":               str,
    "resource_id":                str,
    "frequency":                  float,
    "absolute_count":             int,
    "confidence_before_rejection": str,
    "message":                    str
}
"""

from __future__ import annotations
import fnmatch
from typing import Any


def filter_candidates(
    candidates: list[dict[str, Any]],
    cohort: dict[str, Any],
    entitlement_model: dict[str, Any] | None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Validate candidate entitlements against the governance policy.

    Iterates every candidate and checks it against the rules in the
    entitlement model. Candidates that are rejected by policy are removed
    from the validated list and added to policy_violations.

    Parameters
    ----------
    candidates:
        Non-privileged CORE and COMMON entitlements from privilege_classifier.
    cohort:
        The cohort dict — supplies employeeType for rule lookup.
    entitlement_model:
        Parsed entitlementModel section from Rules.json, or None to skip
        this step entirely.

    Returns (validated_candidates, policy_violations).
    """
    # Step 5.5 is skipped when no entitlement model was provided.
    # All candidates pass through with policy_validated left as None
    # so the output is transparent about the lack of validation.
    if entitlement_model is None:
        return candidates, []

    emp_type = cohort["employeeType"]
    rules = entitlement_model.get("rules", [])

    validated: list[dict[str, Any]] = []
    policy_violations: list[dict[str, Any]] = []

    for candidate in candidates:
        display_name = candidate["display_name"]
        matching_rule = _find_matching_rule(display_name, rules)

        if matching_rule is None:
            # No rule covers this group — it passes through unvalidated
            candidate["policy_validated"] = True
            validated.append(candidate)
            continue

        # Skip example rules that exist only in the stub Rules.json
        if matching_rule.get("_example"):
            candidate["policy_validated"] = True
            validated.append(candidate)
            continue

        permitted_types = matching_rule.get("permittedEmployeeTypes", [])

        if emp_type in permitted_types:
            candidate["policy_validated"] = True
            validated.append(candidate)
        else:
            # Rejected by policy — preserve frequency evidence in the violation
            policy_violations.append(_build_violation(candidate, emp_type, matching_rule))

    return validated, policy_violations


def _find_matching_rule(
    display_name: str,
    rules: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Find the first rule whose groupPattern matches the group display name.

    Uses glob-style matching via fnmatch — the same library used in
    privilege_classifier. First match wins so rule order in Rules.json matters.
    Returns None if no rule matches.
    """
    for rule in rules:
        pattern = rule.get("groupPattern", "")
        if fnmatch.fnmatch(display_name, pattern):
            return rule
    return None


def _build_violation(
    candidate: dict[str, Any],
    emp_type: str,
    rule: dict[str, Any],
) -> dict[str, Any]:
    """Build a POLICY_VIOLATION record from a rejected candidate.

    The frequency and confidence are preserved so the reviewer and the
    Validation Engine can see that this was a real signal — not a low
    frequency outlier that slipped through.
    """
    permitted = rule.get("permittedEmployeeTypes", [])
    hint = rule.get("displayNameHint", "")

    permitted_str = ", ".join(permitted) if permitted else "no employment types"

    return {
        "type":                        "POLICY_VIOLATION",
        "display_name":                candidate["display_name"],
        "resource_id":                 candidate["resource_id"],
        "frequency":                   candidate["frequency"],
        "absolute_count":              candidate["absolute_count"],
        "confidence_before_rejection": candidate["confidence"],
        "message": (
            f"Rejected by entitlement model: {emp_type} cohort cannot hold "
            f"'{candidate['display_name']}' ({hint}). "
            f"Permitted for: {permitted_str}. "
            f"Frequency was {candidate['frequency'] * 100:.1f}% "
            f"({candidate['confidence']}) — high frequency indicates a real "
            "tenant violation. Cross-reference Validation Engine findings."
        ),
    }