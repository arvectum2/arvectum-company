"""Project one owner-supplied, previously verified AMC pilot completion.

No filesystem, clock, network, publication, or authorization is performed.
"""
from datetime import datetime, timedelta
import re


_SCHEMA = "company.mc.pilot-run-receipt/1"
_SCOPE = ("inventory", "base_report", "config")
_FLAGS = ("remote_current_verified", "actual_acceptance_verified", "execution_authorized")
_KEYS = {"schema", "status", "run_name", "receipt_sha256", "assessed_at",
         "prepared_at", "watch_scanned_at", "input_sha256", *_FLAGS}
# Same source evidence limit as the pinned AMC pilot runner.
_MAX_SOURCE_AGE = timedelta(hours=30)
_MAX_CANDIDATES = 1000
_STAMP = r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"


def _time(value, *, watch=False):
    suffix = r"(?:\.[0-9]{1,6})?(?:Z|\+00:00)" if watch else r"\.[0-9]{6}Z"
    if type(value) is not str or re.fullmatch(_STAMP + suffix, value) is None:
        raise ValueError
    return datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)


def _hash(value):
    return type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _pins(pins):
    return (type(pins) is dict and set(pins) == set(_SCOPE)
            and all(_hash(pins[k]) for k in _SCOPE))


def _project(row, pins):
    if (type(row) is not dict or set(row) != _KEYS
            or type(row["schema"]) is not str or row["schema"] != _SCHEMA
            or type(row["status"]) is not str or row["status"] != "complete"
            or not _hash(row["receipt_sha256"])
            or not _pins(row["input_sha256"]) or row["input_sha256"] != pins
            or any(row[key] is not False for key in _FLAGS)):
        raise ValueError
    prepared_text = row["prepared_at"]
    prepared = _time(prepared_text)
    assessed = _time(row["assessed_at"])
    watch = _time(row["watch_scanned_at"], watch=True)
    name = "amc-pilot-" + prepared_text.replace("-", "").replace(":", "").replace(".", "")
    if type(row["run_name"]) is not str or row["run_name"] != name or not (
            watch <= assessed <= prepared and prepared - watch <= _MAX_SOURCE_AGE):
        raise ValueError
    return prepared, assessed, watch, name, row["receipt_sha256"]


def select_latest_supplied_completion(candidates, *, expected_input_sha256,
                                      as_of, required_prepared_not_before):
    """Return scoped report metadata or unknown, without resolving any path.

    `candidates` are bounded explicit projections of already checked v1
    receipts and output bytes in the owner environment. Caller authorization,
    receipt digest, artifact verification and set completeness are not proved
    here. The required caller-supplied floor prevents a previous cycle's
    report from standing in for the intended cycle.
    """
    def result(reason, selected=None):
        return {"status": "fresh" if selected is not None else "unknown",
                "reason": reason, "scope": "explicit_validated_completions_only",
                "selected": selected, **{key: False for key in _FLAGS}}

    try:
        now, lower = _time(as_of), _time(required_prepared_not_before)
    except ValueError:
        return result("invalid_selection_context")
    if (lower > now or not _pins(expected_input_sha256)
            or type(candidates) not in (list, tuple) or len(candidates) > _MAX_CANDIDATES):
        return result("invalid_selection_context")
    if not candidates:
        return result("no_supplied_completion")

    by_run = {}
    by_receipt = {}
    for row in candidates:
        try:
            item = _project(row, expected_input_sha256)
        except ValueError:
            return result("invalid_or_conflicting_completion")
        previous = by_run.setdefault(item[3], item)
        if previous != item:
            return result("invalid_or_conflicting_completion")
        # One exact terminal digest cannot identify two distinct run names.
        if by_receipt.setdefault(item[4], item[3]) != item[3]:
            return result("invalid_or_conflicting_completion")
    prepared, _, watch, name, receipt_sha = max(by_run.values(), key=lambda item: item[0])
    # Never replace a newer unusable candidate with an older one.
    if prepared > now:
        return result("future_completion")
    if prepared < lower:
        return result("no_completion_in_requested_window")
    if now - watch > _MAX_SOURCE_AGE:
        return result("stale_source_evidence")

    def utc_text(value):
        return value.isoformat(timespec="microseconds").replace("+00:00", "Z")

    return result("fresh_supplied_completion", {
        "run_name": name, "receipt_sha256": receipt_sha,
        "prepared_at": utc_text(prepared), "watch_scanned_at": utc_text(watch),
    })
