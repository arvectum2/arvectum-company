"""Pure review-only expansion of the approved historical Company watch scope."""
from copy import deepcopy
import hashlib
import json

from tools.owner_status_watch import (
    BASELINE_SHA256, MAX_REFS, handled_by_collector, load_baseline_bytes,
    collect_evidence,
)

ADDENDUM_SHA256 = "e3292a6ff9017879e6b228e21c1ee41f2b0655eba1945069ace0b4eb2e0e937a"
ADDENDUM_PATH = "docs/operations/OWNER-SOURCE-WATCH-BOARD-ADDENDUM-PROPOSAL-2026-12-27.json"
REPORT_SCHEMA = "arvectum.company.project-source-watch-expanded-review/2"
SCOPE_STATE = "proposal_only_approval_required"


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def expanded_baseline(baseline_raw, addendum_raw):
    """Admit only the exact eight public-source additions in this proposal.

    No authority, approval, discovery, remote fetch, or scheduler.
    """
    original = load_baseline_bytes(baseline_raw)
    _check(type(addendum_raw) is bytes and
           hashlib.sha256(addendum_raw).hexdigest() == ADDENDUM_SHA256,
           "unbound scope addendum")
    doc = json.loads(addendum_raw)
    _check(type(doc) is dict and set(doc)=={
        "schema", "state", "base_snapshot_sha256", "project_count",
        "base_source_refs", "expanded_source_refs", "delegated_source_refs",
        "additions"}, "invalid addendum shape")
    _check(doc["schema"]=="company.amc.watch-board-addendum/1"
           and doc["state"]==SCOPE_STATE and doc["base_snapshot_sha256"]==BASELINE_SHA256
           and (doc["project_count"],doc["base_source_refs"],
                doc["expanded_source_refs"],doc["delegated_source_refs"])==(22,35,43,5)
           and type(doc["additions"]) is list and len(doc["additions"])==8,
           "scope addendum contract")
    candidate=deepcopy(original)
    p=candidate["project_details"]
    all_paths={(ref["repo"],ref["path"]) for x in p.values() for ref in x["source_refs"]}
    labels=set()
    for add in doc["additions"]:
        _check(type(add) is dict and set(add)=={"project","source_ref","blob_oid","sha256","bytes"}
               and add["project"] in p, "unbound project")
        label=add["project"];ref=add["source_ref"]
        _check(type(ref) is dict and set(ref)=={"repo","path","scope","ref"}
               and ref["scope"]=="canonical_commit"
               and ref["repo"] in {r["repo"] for r in p[label]["source_refs"]}
               and ref["path"].endswith("/tasks.md")
               and not handled_by_collector(ref)
               and (ref["repo"],ref["path"]) not in all_paths,
               "unbound or duplicate board locator")
        all_paths.add((ref["repo"],ref["path"]))
        p[label]["source_refs"].append(dict(ref))
        labels.add(label)
    refs=[r for x in p.values() for r in x["source_refs"]]
    prior=[r for x in original["project_details"].values() for r in x["source_refs"]]
    _check(len(labels)==7 and len(refs)==43<=MAX_REFS and len(prior)==35
           and sum(map(handled_by_collector,refs))==sum(map(handled_by_collector,prior))==5
           and {x["repo"] for x in refs}=={x["repo"] for x in prior}
           and original["counts"]==candidate["counts"]
           and original["source"]==candidate["source"],
           "scope consolidation mismatch")
    return candidate


def collect_expanded_review(baseline_raw, addendum_raw, fetch, *, now):
    """Explicit caller-supplied transport; not wired into any active CLI."""
    base=expanded_baseline(baseline_raw,addendum_raw)
    report=collect_evidence(base,fetch,now=now)
    report["schema"]=REPORT_SCHEMA
    report["scope_addendum_sha256"]=ADDENDUM_SHA256
    report["scope_state"]=SCOPE_STATE
    return report
