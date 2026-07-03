"""
graph_collector.py — Online mode data collector.

Calls Microsoft Graph to pull the identity snapshot live from the tenant.
Returns the same normalised snapshot dict as csv_collector so the rest of
the pipeline does not care which collector was used.

Required Graph permissions
--------------------------
    User.Read.All       — read all user profiles and attributes
    Group.Read.All      — read all groups and their properties
    Directory.Read.All  — read group memberships


Returned snapshot shape
-----------------------
{
    "users": [
        {
            "id":                str,
            "displayName":       str,
            "userPrincipalName": str,
            "department":        str,
            "employeeType":      str
        }
    ],
    "groups": [
        {
            "id":                 str,
            "displayName":        str,
            "isAssignableToRole": bool
        }
    ],
    "members": [
        {
            "groupId": str,
            "userId":  str
        }
    ]
}

Implementation status
---------------------
NOT YET IMPLEMENTED — stub only.
The module structure, return contract, and internal function signatures
are final. The actual Graph API calls will be filled in when online mode
is built. At that point validate_args() in CatalogRecommend.py will also
need updating to validate any new online-mode arguments (e.g. --tenant-id).
"""

from __future__ import annotations
from typing import Any


def load() -> dict[str, list[dict[str, Any]]]:
    """Pull a live identity snapshot from Microsoft Graph.

    Calls _get_users(), _get_groups(), and _get_group_members() in turn,
    then returns a snapshot dict in the same shape as csv_collector.load().

    Raises NotImplementedError until the Graph calls are implemented.
    """
    raise NotImplementedError(
        "[graph_collector] Online mode is not yet implemented.\n"
        "Use --mode offline with --users-path, --groups-path, and --members-path."
    )


def _get_access_token() -> str:
    """Obtain a Bearer token from DefaultAzureCredential.

    The token is scoped to https://graph.microsoft.com/.default which
    grants the permissions assigned to the app registration or managed identity.
    """
    raise NotImplementedError


def _get_users(token: str) -> list[dict[str, Any]]:
    """Fetch all users from Graph and return normalised user records.

    Calls GET /v1.0/users with $select to limit the fields returned.
    Pages through all results using @odata.nextLink until exhausted.

    Selected fields: id, displayName, userPrincipalName, department, employeeType
    """
    raise NotImplementedError


def _get_groups(token: str) -> list[dict[str, Any]]:
    """Fetch all groups from Graph and return normalised group records.

    Calls GET /v1.0/groups with $select to limit the fields returned.
    Pages through all results using @odata.nextLink until exhausted.

    Selected fields: id, displayName, isAssignableToRole
    """
    raise NotImplementedError


def _get_group_members(
    token: str,
    group_ids: list[str],
) -> list[dict[str, Any]]:
    """Fetch members for each group and return normalised membership records.

    Calls GET /v1.0/groups/{id}/members for each group ID.
    Only user objects are kept — service principals and other object types
    are filtered out since the cohort analysis is identity-only.

    Returns a flat list of { groupId, userId } records.
    """
    raise NotImplementedError