"""
csv_collector.py — Offline mode data collector.

Reads three standard CSV files and returns a normalised snapshot dict
that the rest of the pipeline consumes. This is the offline equivalent
of graph_collector.py — the snapshot shape is identical so the engine
modules do not care which collector produced it.

Expected CSV schemas
--------------------
users.csv
    id, displayName, userPrincipalName, department, employeeType

groups.csv
    id, displayName, isAssignableToRole
    (isAssignableToRole accepted as: true / false / 1 / 0 / yes)

group_members.csv
    groupId, userId

Returned snapshot shape
-----------------------
{
    "users": [
        {
            "id":               str,
            "displayName":      str,
            "userPrincipalName": str,
            "department":       str,
            "employeeType":     str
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
"""

from __future__ import annotations
import csv
from pathlib import Path
from typing import Any


def load(
    users_path: str | Path,
    groups_path: str | Path,
    members_path: str | Path,
) -> dict[str, list[dict[str, Any]]]:
    """Load and normalise the three offline CSV files.

    Validates that each file exists and contains the required columns
    before returning. Raises FileNotFoundError for missing files and
    ValueError for missing columns so the caller gets a clear signal
    about what went wrong.

    Returns a snapshot dict in the shape documented in the module header.
    """
    users_path = Path(users_path)
    groups_path = Path(groups_path)
    members_path = Path(members_path)

    _assert_exists(users_path, "users")
    _assert_exists(groups_path, "groups")
    _assert_exists(members_path, "members")

    users = _load_users(users_path)
    groups = _load_groups(groups_path)
    members = _load_members(members_path)

    return {"users": users, "groups": groups, "members": members}


def _load_users(path: Path) -> list[dict[str, Any]]:
    """Read users.csv and return a normalised list of user records.

    Only rows with a non-empty id are included — blank rows that slip
    through CSV exports are silently skipped.
    """
    required_columns = {"id", "department", "employeeType"}
    rows = _read_csv(path)
    _assert_columns(rows, required_columns, path)

    return [
        {
            "id":               row["id"].strip(),
            "displayName":      row.get("displayName", "").strip(),
            "userPrincipalName": row.get("userPrincipalName", "").strip(),
            "department":       row["department"].strip(),
            "employeeType":     row["employeeType"].strip(),
        }
        for row in rows
        if row.get("id", "").strip()
    ]


def _load_groups(path: Path) -> list[dict[str, Any]]:
    """Read groups.csv and return a normalised list of group records.

    isAssignableToRole is coerced to a bool — privilege_classifier.py
    uses this flag to detect role-assignable groups without needing to
    re-parse the string at analysis time.
    """
    required_columns = {"id", "displayName"}
    rows = _read_csv(path)
    _assert_columns(rows, required_columns, path)

    return [
        {
            "id":                 row["id"].strip(),
            "displayName":        row["displayName"].strip(),
            "isAssignableToRole": _parse_bool(row.get("isAssignableToRole", "false")),
        }
        for row in rows
        if row.get("id", "").strip()
    ]


def _load_members(path: Path) -> list[dict[str, Any]]:
    """Read group_members.csv and return a normalised list of membership records.

    Rows where either groupId or userId is blank are skipped — these appear
    in some Graph CSV exports as header-only rows or trailing blank lines.
    """
    required_columns = {"groupId", "userId"}
    rows = _read_csv(path)
    _assert_columns(rows, required_columns, path)

    return [
        {
            "groupId": row["groupId"].strip(),
            "userId":  row["userId"].strip(),
        }
        for row in rows
        if row.get("groupId", "").strip() and row.get("userId", "").strip()
    ]


def _read_csv(path: Path) -> list[dict[str, str]]:
    """Read a CSV file and return its rows as a list of dicts.

    Opens with utf-8-sig to handle the BOM that Microsoft tools add to
    CSV exports — without this the first column header gets a invisible
    prefix character that breaks column name lookups.
    """
    with path.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        return list(reader)


def _assert_exists(path: Path, label: str) -> None:
    """Raise FileNotFoundError with a clear message if the path does not exist."""
    if not path.exists():
        raise FileNotFoundError(
            f"[csv_collector] {label} file not found: {path}"
        )


def _assert_columns(
    rows: list[dict[str, str]],
    required: set[str],
    path: Path,
) -> None:
    """Raise ValueError if any required column is missing from the CSV.

    An empty file is allowed — callers handle empty lists gracefully.
    The check only runs when at least one row is present so the column
    headers are available to inspect.
    """
    if not rows:
        return

    actual = set(rows[0].keys())
    missing = required - actual
    if missing:
        raise ValueError(
            f"[csv_collector] {path.name} is missing required columns: "
            f"{', '.join(sorted(missing))}"
        )


def _parse_bool(value: str) -> bool:
    """Coerce a string boolean value to a Python bool.

    Accepts the values that appear in Microsoft Graph CSV exports and
    standard truth representations: true, 1, yes (case-insensitive).
    Everything else is treated as False.
    """
    return value.strip().lower() in {"true", "1", "yes"}