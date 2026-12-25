#!/usr/bin/env python3
"""Offline pilot postprocessor for explicit, already supplied local Git inputs."""
import argparse
import copy
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import sys

from tools.company_mc_brief_projection import EXAMINED, project_brief_counts
from tools.company_mc_local_board_read import observe_local_boards
from tools.company_mc_supplied_board_receipts import _receipt_index

_PRIMARY = "prior_pinned_native_boards_at_observed_public_remote_main"
_ID = ("project_id", "source_scope", "repository", "path")
_FP = ("blob_oid", "sha256", "bytes")
_WATCH_FLAGS = ("automatic_approval", "automatic_source_repin", "canonical_status_modified",
                "organizational_authority_provided", "execution_authorized",
                "business_stage_updated", "actual_acceptance_verified")
_WATCH_SIGNALS = ("changed_source_review_required", "observed_source_unchanged",
                  "unscoped_repo_activity_review", "incomplete_source_evidence",
                  "existing_os_collector_review_required")


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _oid(x, n=40):
    return type(x) is str and re.fullmatch(rf"[a-f0-9]{{{n}}}", x) is not None


def _count(x):
    return type(x) is int and x >= 0


def _label(x):
    return type(x) is str and bool(x.strip()) and x == x.strip()


def _bytes(x):
    return (json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _utc(x):
    _require(type(x) is str and re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|\+00:00)", x), "invalid supplied UTC")
    return datetime.fromisoformat(x.replace("Z", "+00:00"))


def _watch(w):
    fields = {"schema", "source_schema", "scanned_at", "assessed_at", "source_as_of",
              "report_sha256", "source_sha256", "source_blob", "coverage", *_WATCH_FLAGS}
    _require(type(w) is dict and set(w) == fields and w["schema"] == "company.mc.existing-source-watch-summary/1"
             and w["source_schema"] == "arvectum.company.project-source-watch-report/1"
             and w["source_as_of"] == "2026-11-20"
             and w["source_sha256"] == "1911e34f4056d7201bae5524c366be698079da581219ff30aa244b87f1e1b126"
             and w["source_blob"] == "c4addaacf3381f789f2798d0b74cd2413a45d60e"
             and _oid(w["report_sha256"], 64) and all(w[k] is False for k in _WATCH_FLAGS), "invalid supplied watcher summary")
    scan = _utc(w["scanned_at"])
    _require(w["assessed_at"] is None or _utc(w["assessed_at"]) >= scan, "watcher assessment predates observation")
    c = w["coverage"]
    _require(type(c) is dict and set(c) == {"projects", "source_refs", "os_exact_paths_delegated", "review_signals"}
             and type(c["projects"]) is int and c["projects"] == 22 and type(c["source_refs"]) is int and c["source_refs"] == 35
             and type(c["os_exact_paths_delegated"]) is int and c["os_exact_paths_delegated"] == 5, "invalid watcher coverage")
    sig = c["review_signals"]
    _require(type(sig) is dict and set(sig) == set(_WATCH_SIGNALS)
             and all(v is None or _count(v) for v in sig.values()), "invalid watcher signals")
    known = [v for v in sig.values() if v is not None]
    _require(sum(known) <= 22 and (len(known) != len(_WATCH_SIGNALS) or sum(known) == 22), "watcher signal conservation")


def _prior(inventory, report, inventory_sha256, config):
    _require(type(inventory) is dict and inventory.get("schema") == "arvectum.company.mc-task-source-inventory-candidate/1"
             and inventory.get("coverage") == "partial_local_source_markers_not_actual_acceptance"
             and all(inventory.get(k) is False for k in ("complete_company_coverage", "actual_acceptance_verified", "execution_authorized"))
             and type(inventory.get("projects")) is list and bool(inventory["projects"])
             and _oid(inventory_sha256, 64) and type(report) is dict
             and report.get("base_inventory_sha256") == inventory_sha256 and _oid(report.get("base_brief_sha256"), 64), "invalid inventory/report binding")
    p = report["projection"]
    registry = {c["project_id"]: c["label"] for c in p["cards"]}
    obs = [{k: c[k] for k in ("project_id", "label", "coverage", "source_commit", "counts")} for c in p["cards"]]
    _require(_bytes(project_brief_counts(registry=registry, observations=obs, expected_totals=p["summary"])) == _bytes(p)
             and _bytes(report["supplement"]["local_summary"]) == _bytes(p["summary"])
             and report["supplement"]["base_brief_sha256"] == report["base_brief_sha256"], "invalid prior brief projection")
    inventory_ids = {c["project_id"]: c["label"] for c in inventory["projects"]}
    _require(len(inventory_ids) == len(inventory["projects"]) and inventory_ids == registry, "inventory/report identity mismatch")
    _require(type(config) is dict and set(config) == {"schema", "pilot_projects", "local_repositories"}
             and config["schema"] == "company.mc.pilot-local-read-config/1"
             and type(config["pilot_projects"]) is list and bool(config["pilot_projects"])
             and all(_label(v) for v in config["pilot_projects"]) and len(set(config["pilot_projects"])) == len(config["pilot_projects"])
             and set(config["pilot_projects"]) <= set(registry.values()), "invalid explicit pilot labels")
    labels = set(config["pilot_projects"])
    cards = {c["project_id"]: c for c in p["cards"]}
    manifest, ids = [], set()
    for i in inventory["projects"]:
        if i["label"] not in labels:
            continue
        c = cards[i["project_id"]]
        _require(c["coverage"] == EXAMINED and i["board_coverage"] == "selected_native_tasks_boards"
                 and _oid(i["commit"]) and c["source_commit"] == i["commit"] and type(i["boards"]) is list
                 and bool(i["boards"]) and len(i["boards"]) == c["counts"]["native_boards_observed"], "pilot lacks matching prior exact board scope")
        ids.add(i["project_id"])
        for b in i["boards"]:
            manifest.append(dict(project_id=i["project_id"], source_scope=_PRIMARY, repository=i["repository"],
                                 base_commit=i["commit"], **{k: b[k] for k in ("path", *_FP)}))
    _receipt_index(manifest, True)  # existing exact path/identity/fingerprint validation before I/O
    return sorted(manifest, key=lambda r: tuple(r[k] for k in _ID)), ids


def pilot_board_manifest(inventory, report, config, *, inventory_sha256):
    """Validate selected source membership without reads from local Git."""
    manifest, _ = _prior(inventory, report, inventory_sha256, config)
    return manifest


def _local_shape(wrapper, report):
    """Check structural keys of a previous supplied layer before retaining nonpilot rows."""
    _require(type(wrapper) is dict and wrapper.get("schema") == "company.mc.local-board-review-input/1"
             and wrapper.get("base_inventory_sha256") == report["base_inventory_sha256"]
             and wrapper.get("base_brief_sha256") == report["base_brief_sha256"]
             and _oid(wrapper.get("receipt_report_sha256"), 64), "invalid prior local layer binding")
    manifest = wrapper["prior_boards"]
    index = _receipt_index(manifest, True)
    _require(bool(index), "empty prior local scope")
    result = wrapper["report"]
    review = result["receipt_review"]
    _require(result.get("schema") == "company.mc.local-board-read-review/1"
             and result.get("scope") == "explicit_local_git_objects_only"
             and result.get("remote_current_verified") is False
             and review.get("schema") == "company.mc.supplied-board-receipt-review/1"
             and review.get("scope") == "supplied_prior_board_paths_only"
             and review.get("receipt_authentication_verified") is False
             and all(o.get(k) is False for o in (result, review)
                     for k in ("complete_company_coverage", "actual_acceptance_verified", "execution_authorized", "historic_base_modified"))
             and type(review["source_results"]) is list and type(review["project_scope_summaries"]) is list
             and type(result["missing"]) is list, "invalid prior local result qualification")
    by_key = {tuple(r[k] for k in _ID): r for r in review["source_results"]}
    _require(len(by_key) == len(review["source_results"]) and set(by_key) == set(index), "prior local scope mismatch")
    _require(all(r["base_commit"] == index[key]["base_commit"] and r["prior_fingerprint"] == {k:index[key][k] for k in _FP}
                 for key, r in by_key.items()), "prior local fingerprint mismatch")
    groups = {(r["project_id"], r["source_scope"]) for r in manifest}
    summary_keys = {(r["project_id"], r["source_scope"]) for r in review["project_scope_summaries"]}
    _require(groups == summary_keys and len(summary_keys)==len(review["project_scope_summaries"]), "prior local summaries mismatch")
    missing = {tuple(r[k] for k in _ID) for r in result["missing"]}
    _require(len(missing) == len(result["missing"]) and missing == {k for k, r in by_key.items() if r["status"] == "unknown_missing_receipt"}, "prior local missing scope mismatch")
    return manifest, result


def build_pilot_report(inventory, report, watch, config, *, inventory_sha256, observe=observe_local_boards):
    """Use only explicitly mapped local commits; never infer any current remote head."""
    _watch(watch)
    manifest, ids = _prior(inventory, report, inventory_sha256, config)
    # Validate and retain previous nonpilot local observations, not their source text.
    old = report.get("local_board_review")
    retained, retained_result = [], None
    if old is not None:
        prior_manifest, retained_result = _local_shape(old, report)
        retained = [r for r in prior_manifest if r["project_id"] not in ids]
    combined_manifest = sorted(retained + manifest, key=lambda r: tuple(r[k] for k in _ID))
    _receipt_index(combined_manifest, True)
    new = observe(dict(schema="company.mc.local-board-read-input/1",
                       prior_boards=manifest, local_repositories=config["local_repositories"]))
    result = copy.deepcopy(new)
    if retained_result is not None and retained:
        def old_rows(rows):
            return [r for r in rows if r["project_id"] not in ids]
        a, b = result["receipt_review"], retained_result["receipt_review"]
        a["source_results"] += copy.deepcopy(old_rows(b["source_results"]))
        a["project_scope_summaries"] += copy.deepcopy(old_rows(b["project_scope_summaries"]))
        result["missing"] += copy.deepcopy(old_rows(retained_result["missing"]))
        a["source_results"].sort(key=lambda r: tuple(r[k] for k in _ID))
        a["project_scope_summaries"].sort(key=lambda r: (r["project_id"], r["source_scope"]))
        result["missing"].sort(key=lambda r: tuple(r[k] for k in _ID))
    wrapper = dict(schema="company.mc.local-board-review-input/1",
                   base_brief_sha256=report["base_brief_sha256"],base_inventory_sha256=inventory_sha256,
                   receipt_report_sha256=_digest(_bytes(result)),prior_boards=combined_manifest,report=result,
                   pilot_provenance=dict(pilot_project_labels=sorted(config["pilot_projects"]),
                       fresh_local_report_sha256=_digest(_bytes(new)),previous_local_report_sha256=old["receipt_report_sha256"] if old else None,
                       watch_report_sha256=watch["report_sha256"],retained_nonpilot_paths=len(retained)))
    # Check reader/merged scope before emitting; the existing HTML renderer validates
    # individual receipt statuses and counted/unknown aggregate mathematics further.
    _, checked = _local_shape(wrapper, report)
    current_pins = {}
    for r in checked["receipt_review"]["source_results"]:
        if r["current_commit"] is not None:
            repo = r["repository"].lower()
            _require(_oid(r["current_commit"]) and current_pins.get(repo,r["current_commit"]) == r["current_commit"], "mixed retained local revisions")
            current_pins[repo] = r["current_commit"]
    out = copy.deepcopy(report)
    out["source_watch_summary"] = copy.deepcopy(watch)
    out["local_board_review"] = wrapper
    return out


def _pairs(pairs):
    out = {}
    for k, v in pairs:
        _require(k not in out, "duplicate JSON field")
        out[k] = v
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("inventory", "report", "watch", "pilot"):
        parser.add_argument(key, type=Path)
    a = parser.parse_args(argv)
    try:
        raws = [getattr(a, k).read_bytes() for k in ("inventory", "report", "watch", "pilot")]
        values = [json.loads(r.decode("utf-8","strict"),object_pairs_hook=_pairs) for r in raws]
        out = build_pilot_report(*values,inventory_sha256=_digest(raws[0]))
        sys.stdout.buffer.write(_bytes(out))
    except (OSError,UnicodeError,ValueError,KeyError,TypeError):
        print("Invalid pilot inputs; no report emitted.",file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
