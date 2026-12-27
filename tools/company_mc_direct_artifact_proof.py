"""Produce a narrow direct-artifact proof for the AWM owner overview.

All inputs are explicit, already admitted metadata from the trusted owner-private
caller. This is not a receipt/artifact reader or an independent custody check.
No actual report content, source paths, launcher state, counts, or clock.
"""
from tools.company_mc_pilot_completion import select_latest_supplied_completion
from tools.company_mc_pilot_runner import _bytes, _sha
import re

_RECEIPT = "company.mc.pilot-run-receipt/1"
_VERIFIED = "company.mc.verified-pilot-artifacts/1"
_PROOF = "awm.amc-validated-direct-artifacts/1"
_FLAGS = ("remote_current_verified", "actual_acceptance_verified", "execution_authorized")
_SLIM = {"schema", "status", "run_name", "assessed_at", "prepared_at",
         "watch_scanned_at", "input_sha256", *_FLAGS}
_RECEIPT_FIELDS = _SLIM | {"watch_report_sha256", "outputs", "local_revision_observations"}
_OUTPUTS = {"report-input.json", "report.html"}


def _shape(value, keys):
    return type(value) is dict and set(value) == keys


def _hex(value):
    return type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _artifact(value):
    return (_shape(value, {"sha256", "bytes"}) and _hex(value["sha256"])
            and type(value["bytes"]) is int and 0 < value["bytes"] <= (1 << 63) - 1)


def _selected(result, receipt):
    if type(result) is not dict:
        return False
    selected = result.get("selected")
    return (result.get("status") == "fresh" and type(selected) is dict
            and selected.get("run_name") == receipt["run_name"]
            and selected.get("receipt_sha256") == receipt["receipt_sha256"])


def project_direct_artifact_proof(receipt, verified_artifacts, *,
                                  expected_input_sha256, as_of):
    """Return the exact AWM proof shape or None for unadmitted metadata.

    The authorized caller must independently verify the *published terminal*
    receipt's precise bytes/hash, actual output hashes/sizes, same-run scope,
    regular owner-only custody, and direct (not automatic) invocation origin.
    It must supply those held observations, not self-asserted receipt values.
    The caller separately holds the three input pins and explicit canonical UTC
    microsecond as_of. This adapter compares metadata and existing contracts;
    neither its result nor a matching receipt proves filesystem custody.

    A stale watch may remain a historical report observation. It is not a
    current report, successful auto launch, or independently verified watcher.
    """
    if (not _shape(receipt, _RECEIPT_FIELDS)
            or not _shape(verified_artifacts, {
                "schema", "origin", "run_name", "receipt_sha256", "outputs"})
            or verified_artifacts["schema"] != _VERIFIED
            or verified_artifacts["origin"] != "direct"
            or verified_artifacts["run_name"] != receipt["run_name"]
            or receipt["schema"] != _RECEIPT
            or not _hex(receipt["watch_report_sha256"])):
        return None
    seen, stated = verified_artifacts["outputs"], receipt["outputs"]
    revisions = receipt["local_revision_observations"]
    if (not _shape(seen, _OUTPUTS) or not _shape(stated, _OUTPUTS)
            or not all(_artifact(seen[k]) and _artifact(stated[k]) for k in _OUTPUTS)
            or seen != stated or stated["report.html"]["bytes"] > 32 * 1024 * 1024
            or type(revisions) is not list or len(revisions) > 1000
            or not all(type(row) is dict for row in revisions)):
        return None
    terminal_pin = verified_artifacts["receipt_sha256"]
    if not _hex(terminal_pin):
        return None
    try:
        # Reuse the pinned runner's exact canonical serialization/hash rather
        # than create another receipt hashing contract. Actual artifact bytes
        # are held by the authorized caller and are not read here.
        if _sha(_bytes(receipt)) != terminal_pin:
            return None
        row = {k: receipt[k] for k in _SLIM}
        row["receipt_sha256"] = terminal_pin
        prepared = row["prepared_at"]
        result = select_latest_supplied_completion(
            [row], expected_input_sha256=expected_input_sha256,
            as_of=as_of, required_prepared_not_before=prepared)
        if result.get("reason") == "stale_source_evidence" and result.get("selected") is None:
            # The public selector deliberately rejects stale evidence for a
            # current cycle. Revalidate the same historical run at its exact
            # preparation time, never substitute a different older run.
            result = select_latest_supplied_completion(
                [row], expected_input_sha256=expected_input_sha256,
                as_of=prepared, required_prepared_not_before=prepared)
        if not _selected(result, row):
            return None
    except (TypeError, ValueError, KeyError, OverflowError, UnicodeError, RecursionError):
        return None
    return {"schema": _PROOF, "origin": "direct", "receipt_sha256": terminal_pin,
            "report_input": dict(seen["report-input.json"]),
            "report_html": dict(seen["report.html"])}
