"""Sanitize an explicitly supplied Company Source Watch report for AMC.

This is data processing only: no report-directory read, scanner, scheduling,
freshness attestation or WSF-05/07A admission.
"""
from collections import Counter
from datetime import datetime
import hashlib
import json
import re

from tools.owner_status_watch import (
    BASELINE_BLOB, BASELINE_SHA256, BASELINE_COMMIT, OWNER,
    OS_COLLECTOR_REGISTRY_SHA, REPO_PATTERN, SHA_PATTERN, handled_by_collector, scope_class,
)

_SCHEMA = "arvectum.company.project-source-watch-report/1"
_FLAGS = ("automatic_approval", "automatic_source_repin", "canonical_status_modified",
          "organizational_authority_provided", "execution_authorized")
_SIGNALS = ("changed_source_review_required", "observed_source_unchanged",
            "unscoped_repo_activity_review", "incomplete_source_evidence",
            "existing_os_collector_review_required")
_SCOPES = {"canonical_commit", "isolated_local_commit", "local_uncommitted_hash_qualified",
           "local_commit", "qa_branch", "design_branch"}
_BASE = {"schema", "status", "scanned_at", "source_as_of", "source_blob", "source_sha256",
         "source_commit", "repository_owner", "repo_heads", "projects", "coverage", "notes", *_FLAGS}
_COVERAGE = {"projects", "source_refs", "baseline_repos", "additional_repos_scanned",
             "additional_refs", "os_collector_exact_refs_not_refetched", "os_collector_registry_sha256",
             "os_collector_freshness_verified_here", "repos", "review_signals"}
_PROJECT = {"project", "review_signal", "observations", "previous_business_stage",
            "business_stage_updated", "proposed_business_status"}
_OBSERVATION = {"repo", "path", "scope", "baseline_ref", "head", "state"}


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _text(value):
    return isinstance(value, str) and bool(value.strip()) and value == value.strip()


def _count(value):
    return type(value) is int and value >= 0


def _sha(value):
    return isinstance(value, str) and SHA_PATTERN.fullmatch(value) is not None


def _utc(value):
    _require(isinstance(value, str) and re.fullmatch(
        r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|\+00:00)", value),
        "invalid UTC timestamp")
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise ValueError("invalid UTC timestamp") from None


def _signal(states):
    # Same precedence as owner_status_watch.collect_evidence.
    if "tracked_path_changed" in states:
        return _SIGNALS[0]
    if states & {"unknown", "manual_source"}:
        return _SIGNALS[3]
    if "unrelated_repo_activity" in states:
        return _SIGNALS[2]
    if "os_collector_owned_unverified_here" in states:
        return _SIGNALS[4]
    return _SIGNALS[1]


def _observation(row, heads):
    _require(isinstance(row, dict) and _OBSERVATION <= set(row) <= _OBSERVATION | {"reason", "change"},
             "invalid observation fields")
    repo, path, scope, ref, head, state = (row[k] for k in
        ("repo", "path", "scope", "baseline_ref", "head", "state"))
    _require(_text(repo) and REPO_PATTERN.fullmatch(repo) and repo not in (".", "..")
             and _text(path) and not any(x in path for x in ("\\", "\x00", "\n", "\r"))
             and all(p not in ("", ".", "..") for p in path.split("/"))
             and isinstance(scope, str) and scope in _SCOPES
             and isinstance(ref, str) and re.fullmatch(r"[a-f0-9]{7,40}", ref)
             and (scope != "canonical_commit" or _sha(ref))
             and (head is None or _sha(head)) and isinstance(state, str), "invalid source identity")
    delegated = handled_by_collector({"repo":repo, "path":path, "scope":scope})
    if delegated:
        _require(state == "os_collector_owned_unverified_here" and head is None,
                 "delegated source must remain unverified")
    elif scope_class(scope) != "canonical":
        _require(state == "manual_source", "noncanonical source must remain manual")
    else:
        repo_head = heads.get(repo)
        _require(repo_head is not None and head == repo_head.get("head"),
                 "source observation not bound to repository head")
        _require(state in {"unknown", "tracked_path_changed", "unrelated_repo_activity",
                           "source_path_unchanged"}, "invalid canonical observation state")
        if repo_head["state"] == "unavailable":
            _require(state == "unknown", "unavailable head must remain unknown")
        if state == "source_path_unchanged":
            _require(head == ref, "unchanged source revision mismatch")
        if state in {"tracked_path_changed", "unrelated_repo_activity"}:
            _require(_sha(head) and head != ref, "changed source revision mismatch")
    if state in {"unknown", "manual_source", "os_collector_owned_unverified_here"}:
        _require(_text(row.get("reason")), "missing unknown observation reason")
    else:
        _require("reason" not in row, "unexpected observation reason")
    if state == "tracked_path_changed":
        changed = row.get("change")
        _require(isinstance(changed, list) and bool(changed) and all(
            isinstance(c, dict) and set(c) == {"path", "previous_path", "status"}
            and _text(c["path"]) and (c["previous_path"] is None or _text(c["previous_path"]))
            and _text(c["status"]) and path in (c["path"], c["previous_path"])
            for c in changed), "invalid tracked path change")
    else:
        _require("change" not in row, "unexpected change evidence")
    return repo, delegated, scope == "canonical_commit" and not delegated


def sanitize_source_watch_summary(report, report_sha256, assessed_at=None):
    """Return the exact PR92 display fields; no raw source rows or labels."""
    return _sanitize(report, report_sha256, assessed_at)


def _sanitize(report, report_sha256, assessed_at, *, nrefs=35):
    _require(isinstance(report, dict) and set(report) == _BASE,
             "invalid source watch envelope")
    _require(report["schema"] == _SCHEMA and report["status"] == "derived_candidate_review_only"
             and report["source_as_of"] == "2026-11-20" and report["source_blob"] == BASELINE_BLOB
             and report["source_sha256"] == BASELINE_SHA256 and report["source_commit"] == BASELINE_COMMIT
             and report["repository_owner"] == OWNER and all(report[k] is False for k in _FLAGS),
             "source watch baseline or flags mismatch")
    scanned = _utc(report["scanned_at"])
    if assessed_at is not None:
        _require(_utc(assessed_at) >= scanned, "assessment predates observation")
    _require(isinstance(report["notes"], list) and all(_text(x) for x in report["notes"]),
             "invalid source watch notes")
    heads, projects, coverage = report["repo_heads"], report["projects"], report["coverage"]
    _require(isinstance(heads, dict) and isinstance(projects, list) and len(projects) == 22
             and isinstance(coverage, dict) and set(coverage) == _COVERAGE, "invalid watch coverage")
    for repo, row in heads.items():
        _require(_text(repo) and isinstance(row, dict) and (
            (set(row) == {"state", "head"} and row["state"] == "public_main_observed" and _sha(row["head"]))
            or (set(row) == {"state", "reason"} and row["state"] == "unavailable" and _text(row["reason"]))),
            "invalid repository head observation")
    labels, repos, independent, counts = set(), set(), set(), Counter()
    delegated_paths = set()
    refs = delegated = 0
    for p in projects:
        _require(isinstance(p, dict) and set(p) == _PROJECT and _text(p["project"])
                 and p["project"] not in labels and p["review_signal"] in _SIGNALS
                 and isinstance(p["previous_business_stage"], str) and p["business_stage_updated"] is False
                 and p["proposed_business_status"] is None and isinstance(p["observations"], list)
                 and bool(p["observations"]), "invalid project watch observation")
        labels.add(p["project"])
        states, observed_refs = set(), set()
        for row in p["observations"]:
            repo, is_delegated, is_independent = _observation(row, heads)
            identity = (repo, row["path"], row["scope"], row["baseline_ref"])
            _require(identity not in observed_refs, "duplicate source observation in project")
            observed_refs.add(identity)
            if is_delegated:
                delegated_paths.add((repo, row["path"]))
            repos.add(repo)
            if is_independent:
                independent.add(repo)
            refs += 1
            delegated += int(is_delegated)
            states.add(row["state"])
        signal = _signal(states)
        _require(signal == p["review_signal"], "project review signal mismatch")
        counts[signal] += 1
    _require(len(labels) == 22 and refs == nrefs and delegated == 5 and len(repos) == 20
             and len(delegated_paths) == 5 and len(independent) == 14
             and set(heads) == independent, "fixed source coverage mismatch")
    expected = {"projects":22, "source_refs":nrefs, "baseline_repos":20, "additional_refs":nrefs-5,
                "additional_repos_scanned":14, "os_collector_exact_refs_not_refetched":5, "repos":14}
    _require(all(_count(coverage[k]) and coverage[k] == v for k,v in expected.items())
             and coverage["os_collector_registry_sha256"] == OS_COLLECTOR_REGISTRY_SHA
             and coverage["os_collector_freshness_verified_here"] is False, "coverage fields mismatch")
    reported = coverage["review_signals"]
    _require(isinstance(reported, dict) and set(reported) <= set(_SIGNALS)
             and all(_count(v) for v in reported.values())
             and all(reported.get(k, 0) == counts[k] for k in _SIGNALS), "review signal counts mismatch")
    # Bind caller's digest to the existing safe_save canonical JSON bytes; this
    # cannot authenticate that the file was actually written by the watcher.
    _require(isinstance(report_sha256, str) and re.fullmatch(r"[0-9a-f]{64}", report_sha256),
             "invalid supplied report digest")
    try:
        binary = json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True).encode("utf-8") + b"\n"
    except (UnicodeError, ValueError, TypeError):
        raise ValueError("invalid report serialization") from None
    _require(hashlib.sha256(binary).hexdigest() == report_sha256, "report digest mismatch")
    return {"schema":"company.mc.existing-source-watch-summary/1", "source_schema":_SCHEMA,
            "scanned_at":report["scanned_at"], "assessed_at":assessed_at, "source_as_of":report["source_as_of"],
            "report_sha256":report_sha256, "source_sha256":report["source_sha256"], "source_blob":report["source_blob"],
            "coverage":{"projects":22, "source_refs":nrefs, "os_exact_paths_delegated":5,
                        "review_signals":{k:counts[k] for k in _SIGNALS}},
            **{k:False for k in _FLAGS}, "business_stage_updated":False, "actual_acceptance_verified":False}
