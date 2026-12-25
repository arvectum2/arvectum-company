"""Compare explicitly supplied historical portfolio rows and source pins.

This is a historical consistency check, not an operational project inventory.
It cannot determine current priorities, review completion, or source authenticity.
"""
import re

_FIELDS = frozenset(("id", "label", "repository", "disposition",
                     "recorded_priority", "role"))
_PORT_IDS = frozenset(f"PORT-{number:03d}" for number in range(1, 9))


def _rows(items):
    if type(items) is not list or len(items) != len(_PORT_IDS):
        raise ValueError("expected eight historical portfolio rows")
    indexed = {}
    for row in items:
        if type(row) is not dict or set(row) != _FIELDS:
            raise ValueError("invalid historical row fields")
        if not all(type(v) is str and v.strip() for v in row.values()):
            raise ValueError("invalid historical row value")
        key = row["id"]
        if key not in _PORT_IDS or key in indexed:
            raise ValueError("unknown or duplicate historical portfolio node")
        indexed[key] = row
    return indexed


def _pins(commit, blobs):
    if type(commit) is not str or not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("invalid source commit pin")
    if type(blobs) is not dict or not blobs:
        raise ValueError("missing source blob pins")
    if not all(type(k) is str and k.strip() and type(v) is str
               and re.fullmatch(r"[0-9a-f]{40}", v) for k, v in blobs.items()):
        raise ValueError("invalid source blob pins")
    return commit, blobs


def validate_historical_portfolio_snapshot(*, rows, canonical_rows,
                                           source_commit, source_blobs,
                                           expected_commit, expected_blobs):
    """Return None only when caller-supplied historical facts match exactly.

    No files, Git commands, writes or state transitions occur here. The caller
    must independently obtain the exact canonical historical facts and pins.
    Row order is immaterial; values and complete membership must match.
    """
    if _pins(source_commit, source_blobs) != _pins(expected_commit, expected_blobs):
        raise ValueError("historical source pin mismatch")
    if _rows(rows) != _rows(canonical_rows):
        raise ValueError("historical portfolio row mismatch")
