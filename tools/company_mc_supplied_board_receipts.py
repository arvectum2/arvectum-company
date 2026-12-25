"""Review-only counts from supplied exact-board receipt metadata and text.

No source discovery, fetching, scheduling, admission or history modification.
A structurally matching receipt is not authentication of a remote observation.
"""
from datetime import datetime
import re

from tools.native_spec_inventory import task_marker_observations
from tools.owner_status_watch import git_blob_sha256

_SCOPES = {"prior_pinned_native_boards_at_observed_public_remote_main",
           "public_remote_main_observed"}
_ID = ("project_id", "source_scope", "repository", "path")
_FINGERPRINT = ("blob_oid", "sha256", "bytes")
_BASE = set(_ID + _FINGERPRINT + ("base_commit",))
_CURRENT = set(_ID + _FINGERPRINT + ("current_commit", "observed_utc"))
_MARKERS = ("checked_unverified", "open", "unknown_duplicate_id", "unknown_marker",
            "unparsed_marker_rows", "marker_occurrences")


def _oid(value, length=40):
    return isinstance(value, str) and re.fullmatch(rf"[0-9a-f]{{{length}}}", value)


def _text(value):
    return isinstance(value, str) and bool(value) and value == value.strip()


def _receipt_index(rows, prior):
    if not isinstance(rows, list):
        raise ValueError("explicit board list required")
    index, path_keys, repo_revisions = {}, set(), {}
    for row in rows:
        if not isinstance(row, dict) or (
            (set(row) != _BASE) if prior else
            (set(row) not in (_CURRENT, _CURRENT | {"board_text"}))
        ):
            raise ValueError("invalid board receipt fields")
        project, scope, repo, path = (row[k] for k in _ID)
        if (not _text(project) or not isinstance(scope, str) or scope not in _SCOPES
            or not _text(repo) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", repo)
            or not _text(path) or any(c in path for c in ("\\", "\x00", "\n", "\r"))
            or any(p in ("", ".", "..") for p in path.split("/"))
            or path.split("/")[-1] != "tasks.md"):
            raise ValueError("invalid board identity")
        revision = row["base_commit" if prior else "current_commit"]
        if (not _oid(revision) or not _oid(row["blob_oid"])
            or not _oid(row["sha256"], 64)
            or type(row["bytes"]) is not int or row["bytes"] < 0):
            raise ValueError("invalid board fingerprint")
        if not prior:
            ts = row["observed_utc"]
            if not isinstance(ts, str) or not re.fullmatch(
                r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{3})?Z", ts
            ):
                raise ValueError("explicit UTC receipt time required")
            try:
                datetime.fromisoformat(ts.replace("Z", "+00:00"))
            except ValueError:
                raise ValueError("invalid UTC receipt time") from None
            if "board_text" in row and not isinstance(row["board_text"], str):
                raise ValueError("board text must be explicit text")
        key = tuple(row[k] for k in _ID)
        path_key = (repo.lower(), path)
        if key in index or path_key in path_keys:
            raise ValueError("duplicate or overlapping board identity")
        path_keys.add(path_key)
        if repo.lower() in repo_revisions and repo_revisions[repo.lower()] != revision:
            raise ValueError("mixed revisions in a repository")
        repo_revisions[repo.lower()] = revision
        index[key] = row
    return index


def _counts(text):
    parsed = task_marker_observations(text)
    counts = {k: parsed["task_counts"].get(k, 0) for k in _MARKERS[:-2]}
    counts["unparsed_marker_rows"] = len(parsed["unparsed_markers"])
    counts["marker_occurrences"] = parsed["marker_occurrences"]
    return counts


def _observe(base, row):
    if row is None:
        return "unknown_missing_receipt", None
    same_sha = base["sha256"] == row["sha256"]
    same_blob = base["blob_oid"] == row["blob_oid"]
    if (same_sha != same_blob or (same_sha and base["bytes"] != row["bytes"])
        or (base["base_commit"] == row["current_commit"] and not same_sha)):
        return "unknown_inconsistent_fingerprint", None
    if "board_text" not in row:
        return ("unchanged_fingerprint_counts_not_recomputed" if same_sha
                else "unknown_changed_content_without_text"), None
    text = row["board_text"]
    try:
        data = text.encode("utf-8", "strict")
    except UnicodeError:
        return "unknown_invalid_text_encoding", None
    blob, digest = git_blob_sha256(data)
    if (blob, digest, len(data)) != tuple(row[k] for k in _FINGERPRINT):
        return "unknown_receipt_content_mismatch", None
    return ("unchanged_text_counted" if same_sha else "changed_text_counted"), _counts(text)


def observe_supplied_board_receipts(prior_boards, current_receipts):
    """Count only verified supplied text, preserve primary/supplemental scope.

    A missing board and an unchanged receipt without text do not show zero
    current markers. Prior counts are deliberately outside this interface.
    """
    prior, current = _receipt_index(prior_boards, True), _receipt_index(current_receipts, False)
    if not prior:
        raise ValueError("nonempty explicit prior board scope required")
    if not current.keys() <= prior.keys():
        raise ValueError("receipt outside prior board scope")
    rows, groups = [], {}
    for key, base in sorted(prior.items()):
        receipt = current.get(key)
        status, counts = _observe(base, receipt)
        row = dict(zip(_ID, key))
        row.update(base_commit=base["base_commit"],
                   prior_fingerprint={k: base[k] for k in _FINGERPRINT},
                   current_commit=receipt["current_commit"] if receipt else None,
                   supplied_current_fingerprint={k: receipt[k] for k in _FINGERPRINT} if receipt else None,
                   supplied_observed_utc=receipt["observed_utc"] if receipt else None,
                   status=status, counts=counts)
        rows.append(row)
        groups.setdefault((row["project_id"], row["source_scope"]), []).append(row)
    summaries = []
    for (project, scope), scoped in sorted(groups.items()):
        known = [r["counts"] for r in scoped if r["counts"] is not None]
        summaries.append({"project_id": project, "source_scope": scope,
                          "expected_prior_paths": len(scoped), "counted_paths": len(known),
                          "paths_without_recomputed_counts": len(scoped) - len(known),
                          "counts": {k: sum(c[k] for c in known) for k in _MARKERS}
                                    if len(known) == len(scoped) else None})
    return {"schema": "company.mc.supplied-board-receipt-review/1",
            "scope": "supplied_prior_board_paths_only",
            "receipt_authentication_verified": False,
            "complete_company_coverage": False, "actual_acceptance_verified": False,
            "execution_authorized": False, "historic_base_modified": False,
            "source_results": rows, "project_scope_summaries": summaries}
