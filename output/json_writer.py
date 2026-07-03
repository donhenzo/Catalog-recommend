"""
json_writer.py — Writes packages_recommended.json.

Serialises the full pipeline result into the JSON contract defined in the
spec. This file is the machine-readable output — it is consumed by the JML
engine at provision time and by CatalogProvision.py (future) which will
create the actual access packages in Entra Entitlement Management.

The schema must remain stable. If new fields are added, they should be
additive — do not rename or remove existing fields without updating the
JML engine to match.
"""

from __future__ import annotations
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

OUTPUT_FILENAME = "packages_recommended.json"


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
    thresholds: dict[str, Any],
    input_mode: str,
    policy_validation_active: bool,
) -> Path:
    """Serialise the full pipeline result to packages_recommended.json.

    Builds the complete output payload and writes it as pretty-printed JSON.
    The generated_at timestamp is UTC so the file is unambiguous regardless
    of where the tool is run.

    Parameters
    ----------
    output_dir:
        Directory to write to — must exist before calling this function.
        Created by CatalogRecommend.py before the pipeline runs.
    candidate_packages:
        Per-cohort package dicts from the pipeline, after overlap detection
        has removed any shared entitlements.
    corporate_standard_package:
        AP_Corporate_Standard dict from overlap_detector, or None if no
        groups met the shared resource threshold.
    low_adoption_resources:
        Low adoption resource list from adoption_scanner — the fallback
        category once privileged, skipped-cohort, specialist, and legacy
        explanations have all been ruled out.
    skipped_cohorts:
        Cohorts discarded for being below min_cohort_size.
    thresholds:
        The resolved threshold values from CLI args — included in the output
        so the file is self-documenting about the settings used to produce it.
    input_mode:
        "online" or "offline".
    policy_validation_active:
        True if an entitlement model was supplied and Step 5.5 ran.

    Returns the path of the written file.
    """
    payload = {
        "generated_at":      datetime.now(timezone.utc).isoformat(),
        "input_mode":        input_mode,
        "policy_validation": "active" if policy_validation_active else "skipped",
        "cohort_count":      len(candidate_packages),
        "thresholds":        thresholds,
        "candidate_packages":          candidate_packages,
        "shared_packages":             shared_packages,
        "privileged_resources":         privileged_resources,
        "skipped_cohort_resources":     skipped_cohort_resources,
        "specialist_resources":         specialist_resources,
        "legacy_resources":             legacy_resources,
        "low_adoption_resources":       low_adoption_resources,
        "skipped_cohorts":             skipped_cohorts,
    }

    out_path = output_dir / OUTPUT_FILENAME
    with out_path.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)

    return out_path