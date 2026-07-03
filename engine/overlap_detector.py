"""
overlap_detector.py — Step 7: Shared resource detection → shared packages.

After all cohorts have been scored and filtered, this module looks across
all candidate packages and finds entitlements that appear as CORE or COMMON
(and passed policy validation) in three or more distinct cohorts spanning
different departments.

Clustering strategy
-------------------
Groups are clustered into shared packages by consumer set similarity rather
than exact consumer set equality. This prevents one entitlement per package
when groups have slightly different but heavily overlapping consumer sets.

Algorithm:
    1. Find all groups meeting the threshold (3+ cohorts, 2+ departments)
    2. Sort groups by consumer count descending
    3. The largest consumer set becomes the anchor for the first cluster
    4. Any group whose consumers overlap >= CLUSTER_SIMILARITY_THRESHOLD
       with the anchor joins that cluster
    5. Remaining groups seed new clusters and repeat
    6. Each cluster becomes one shared package

Naming strategy
---------------
    >= CORPORATE_COHORT_RATIO of all cohorts → Corporate Standard
    <  CORPORATE_COHORT_RATIO               → derive from common department words

Multiple shared packages can form in a single run.
"""

from __future__ import annotations
from collections import defaultdict
from typing import Any

SHARED_COHORT_THRESHOLD    = 3
CLUSTER_SIMILARITY_THRESHOLD = 0.60
CORPORATE_COHORT_RATIO     = 0.60


def detect(
    candidate_packages: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    """Find cross-cohort shared entitlements and propose shared packages.

    Returns a three-tuple:
        shared_packages   — list of proposed shared packages (may be empty)
        updated_packages  — candidate packages with shared entitlements removed
        inherited_map     — maps system_identifier → list of entitlements removed
    """
    total_cohorts = len(candidate_packages)

    # Track which cohorts and departments each group appears in
    group_cohort_map: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"entry": None, "cohort_ids": set(), "departments": set()}
    )

    for package in candidate_packages:
        system_id  = package["system_identifier"]
        department = package["cohort"]["department"]

        for entry in package.get("direct_entitlements", []):
            group_id = entry["resource_id"]
            group_cohort_map[group_id]["entry"] = entry
            group_cohort_map[group_id]["cohort_ids"].add(system_id)
            group_cohort_map[group_id]["departments"].add(department)

    # Filter to groups meeting the threshold
    qualifying: list[dict[str, Any]] = []
    for group_id, data in group_cohort_map.items():
        if (len(data["cohort_ids"]) >= SHARED_COHORT_THRESHOLD
                and len(data["departments"]) > 1):
            qualifying.append({
                "group_id":    group_id,
                "entry":       data["entry"],
                "cohort_ids":  data["cohort_ids"],
                "departments": data["departments"],
            })

    if not qualifying:
        return [], candidate_packages, {}

    # Sort by consumer count descending — broadest groups anchor their cluster
    qualifying.sort(key=lambda g: len(g["cohort_ids"]), reverse=True)

    # Cluster groups by consumer set similarity
    clusters: list[list[dict[str, Any]]] = []
    for group in qualifying:
        placed = False
        for cluster in clusters:
            anchor     = cluster[0]
            similarity = _jaccard(group["cohort_ids"], anchor["cohort_ids"])
            if similarity >= CLUSTER_SIMILARITY_THRESHOLD:
                cluster.append(group)
                placed = True
                break
        if not placed:
            clusters.append([group])

    # Build one shared package per cluster.
    # Clusters are sorted broadest-first so AP_Corporate_Standard always
    # forms first and cluster indices reflect descending breadth.
    shared_packages: list[dict[str, Any]] = []
    all_shared_group_ids: set[str] = set()
    cluster_index = 1

    for cluster in clusters:
        # The union of all consumers in this cluster
        consuming_cohorts = sorted({
            cid for g in cluster for cid in g["cohort_ids"]
        })
        consuming_depts = sorted({
            dept for g in cluster for dept in g["departments"]
        })

        package_name, package_id = _derive_package_name(
            consuming_depts, consuming_cohorts, total_cohorts, cluster_index
        )
        # Only increment the cluster index for non-corporate packages
        if package_id != "AP_Corporate_Standard":
            cluster_index += 1

        entitlements = []
        for g in sorted(cluster, key=lambda x: x["entry"]["display_name"]):
            entry = dict(g["entry"])
            entry["shared_across_cohorts"] = sorted(g["cohort_ids"])
            entitlements.append(entry)
            all_shared_group_ids.add(g["group_id"])

        shared_packages.append({
            "display_name":      package_name,
            "system_identifier": package_id,
            "rationale": (
                f"Entitlements appearing across {len(consuming_cohorts)} cohorts "
                f"spanning {len(consuming_depts)} departments: "
                f"{', '.join(consuming_depts)}."
            ),
            "recommended_entitlements": entitlements,
            "consumed_by": consuming_cohorts,
        })

    # Sort shared packages — broader packages first
    shared_packages.sort(key=lambda p: len(p["consumed_by"]), reverse=True)

    # Build inherited_map — records what was removed from each package
    inherited_map: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for group in qualifying:
        if group["group_id"] in all_shared_group_ids:
            for cohort_id in group["cohort_ids"]:
                inherited_map[cohort_id].append(group["entry"])

    updated_packages = _remove_shared_from_packages(
        candidate_packages, all_shared_group_ids
    )

    return shared_packages, updated_packages, dict(inherited_map)


def _jaccard(set_a: set, set_b: set) -> float:
    """Compute Jaccard similarity between two sets.

    Returns the ratio of intersection to union — 1.0 means identical sets,
    0.0 means no overlap. Used to decide whether two groups belong in the
    same shared package cluster.
    """
    if not set_a and not set_b:
        return 1.0
    intersection = len(set_a & set_b)
    union        = len(set_a | set_b)
    return intersection / union


def _derive_package_name(
    departments: list[str],
    consuming_cohorts: list[str],
    total_cohorts: int,
    cluster_index: int = 1,
) -> tuple[str, str]:
    """Derive a display name and system identifier for a shared package.

    Corporate Standard is the only named package — it is the one universal
    baseline and its name has clear meaning to any IAM engineer.

    All other clusters are named sequentially: AP_Shared_Cluster_1,
    AP_Shared_Cluster_2, etc. The engine discovers clusters — humans
    name them when creating the packages in Entra. The rationale field
    carries the meaningful information: which cohorts share these groups.

    Returns (display_name, system_identifier).
    """
    coverage = len(consuming_cohorts) / total_cohorts if total_cohorts else 0

    if coverage >= CORPORATE_COHORT_RATIO:
        return "Corporate Standard", "AP_Corporate_Standard"

    display_name = f"Shared Cluster {cluster_index}"
    system_id    = f"AP_Shared_Cluster_{cluster_index}"
    return display_name, system_id


def _remove_shared_from_packages(
    candidate_packages: list[dict[str, Any]],
    shared_group_ids: set[str],
) -> list[dict[str, Any]]:
    """Remove shared entitlements from individual cohort packages."""
    updated: list[dict[str, Any]] = []
    for package in candidate_packages:
        updated_package = dict(package)
        updated_package["direct_entitlements"] = [
            entry for entry in package.get("direct_entitlements", [])
            if entry["resource_id"] not in shared_group_ids
        ]
        updated.append(updated_package)
    return updated