#!/usr/bin/env python3
"""Expand a partial offline report with explicit, pinned linked-board observations."""
import argparse
import copy
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit

from tools.company_mc_brief_projection import project_brief_counts, NO_BOARD
from tools.company_mc_source_supplements import project_source_supplements, PUBLIC_REMOTE, ISOLATED

_SCOPE = "public_remote_pinned_linked_integration_or_review_board"
_MARKS = ("open", "checked_unverified", "unknown_duplicate_id", "unknown_marker")
_METRICS = ("native_boards", "open_markers", "literal_definition_ids", "unparsed_marker_rows")
_ROW = set("label repo commit path sha256 ids counts marker_occurrences duplicate_ids unparsed_markers strict_parser acceptance_verified source_scope observed_utc blob_oid bytes url source_refs complete_project_coverage".split())


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _count(x):
    return type(x) is int and x >= 0


def _oid(x, n=40):
    return type(x) is str and re.fullmatch(rf"[a-f0-9]{{{n}}}", x) is not None


def _text(x):
    return type(x) is str and bool(x.strip()) and x == x.strip()


def _path(x):
    return (_text(x) and not any(c in x for c in ("\\", "\x00", "\r", "\n"))
            and all(part not in ("", ".", "..") for part in x.split("/")))


def _utc_date(x):
    _require(type(x) is str and re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{3})?Z", x), "invalid observation UTC")
    return datetime.fromisoformat(x.replace("Z", "+00:00")).date().isoformat()


def _json_bytes(x):
    return (json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _same(a, b):
    return _json_bytes(a) == _json_bytes(b)


def _repository(r):
    u = urlsplit(r["url"])
    parts = u.path.split("/")
    _require(u.scheme == "https" and u.netloc == "github.com" and not u.query and not u.fragment
             and len(parts) >= 6 and parts[0] == "" and parts[3] == "blob"
             and parts[4] == r["commit"] and "/".join(parts[5:]) == r["path"]
             and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}", parts[1])
             and type(r["repo"]) is str and parts[2].lower() == r["repo"].lower()
             and re.fullmatch(r"[A-Za-z0-9_.-]+", parts[2])
             and parts[2] not in (".", "..") and not parts[2].lower().endswith(".git"), "invalid pinned public board locator")
    return (parts[1] + "/" + parts[2]).lower()


def _linked_rows(linked, as_of, cards_by_label, prior_rows):
    _require(type(linked) is dict and linked.get("schema") == "arvectum.company.mc-linked-board-and-roadmap-evidence/1"
             and all(linked.get(k) is False for k in ("complete_company_coverage", "actual_acceptance_verified", "execution_authorized"))
             and _oid(linked.get("prior_gap_report_sha256"), 64) and _oid(linked.get("source_observer_sha256"), 64)
             and _text(linked.get("scope")) and _count(linked.get("source_docs_observed")) and linked["source_docs_observed"] > 0 and type(linked.get("linked_board_rows")) is list
             and bool(linked["linked_board_rows"]) and type(linked.get("roadmap_context_rows")) is list, "invalid linked observation report")
    existing_projects = {r["project_id"] for r in prior_rows}
    existing_repos = {r["source_id"] for r in prior_rows if r["source_scope"] == PUBLIC_REMOTE}
    seen, groups, repo_projects, provenance, source_docs = set(), {}, {}, [], set()
    totals = dict.fromkeys(("boards", "ids", "open_markers", "checked_unverified", "duplicate_ids", "unparsed_markers", "marker_occurrences"), 0)
    for r in linked["linked_board_rows"]:
        _require(type(r) is dict and set(r) == _ROW and _text(r["label"]) and r["label"] in cards_by_label
                 and _oid(r["commit"]) and _oid(r["blob_oid"]) and _oid(r["sha256"], 64)
                 and _path(r["path"]) and r["path"].split("/")[-1] == "tasks.md"
                 and _text(r["url"]) and r["source_scope"] == _SCOPE
                 and r["acceptance_verified"] is False and r["complete_project_coverage"] is False
                 and r["strict_parser"] in ("PASS", "HOLD") and _utc_date(r["observed_utc"]) == as_of
                 and all(_count(r[k]) for k in ("ids", "bytes", "duplicate_ids", "unparsed_markers", "marker_occurrences")), "invalid linked board observation")
        c = cards_by_label[r["label"]]
        pid, repo = c["project_id"], _repository(r)
        _require(c["coverage"] == NO_BOARD and c["counts"]["native_boards_observed"] == 0
                 and pid not in existing_projects and repo not in existing_repos
                 and repo_projects.get(repo, pid) == pid
                 and (repo, r["commit"], r["path"]) not in seen, "linked scope overlaps prior source or another project")
        repo_projects[repo] = pid
        seen.add((repo, r["commit"], r["path"]))
        counts = r["counts"]
        _require(type(counts) is dict and set(counts) <= set(_MARKS)
                 and all(_count(v) for v in counts.values()) and sum(counts.values()) == r["ids"]
                 and counts.get("unknown_duplicate_id", 0) == r["duplicate_ids"], "linked marker counts inconsistent")
        minimum = r["ids"] + r["duplicate_ids"] + r["unparsed_markers"]
        _require(r["marker_occurrences"] >= minimum and (r["duplicate_ids"] or r["marker_occurrences"] == minimum)
                 and (r["strict_parser"] != "PASS" or not (r["duplicate_ids"] or r["unparsed_markers"] or counts.get("unknown_marker", 0))), "linked marker conservation mismatch")
        refs = r["source_refs"]
        _require(type(refs) is list and bool(refs) and all(type(x) is dict and set(x) == {"path", "line", "link_label"}
                 and _path(x["path"]) and _count(x["line"]) and x["line"] > 0 and _text(x["link_label"]) for x in refs)
                 and len({(x["path"], x["line"], x["link_label"]) for x in refs}) == len(refs), "invalid explicit source links")
        source_docs.update((repo, r["commit"], x["path"]) for x in refs)
        g = groups.setdefault(pid, dict(project_id=pid, source_scope=PUBLIC_REMOTE, source_id=repo,
                                       source_commit=r["commit"], counts=dict(native_boards=0, open_markers=0,
                                                                              literal_definition_ids=None, unparsed_marker_rows=0)))
        _require(g["source_id"] == repo and g["source_commit"] == r["commit"], "mixed linked project repository or revision")
        g["counts"]["native_boards"] += 1
        g["counts"]["open_markers"] += counts.get("open", 0)
        g["counts"]["unparsed_marker_rows"] += r["unparsed_markers"]
        totals["boards"] += 1
        totals["ids"] += r["ids"]
        totals["open_markers"] += counts.get("open", 0)
        totals["checked_unverified"] += counts.get("checked_unverified", 0)
        for k in ("duplicate_ids", "unparsed_markers", "marker_occurrences"):
            totals[k] += r[k]
        provenance.append(dict(project_id=pid, source_id=repo, board=copy.deepcopy(r)))
    _require(_same(totals, linked.get("linked_boards")) and len(source_docs) <= linked["source_docs_observed"], "linked aggregate mismatch")
    provenance.sort(key=lambda x: (x["source_id"], x["board"]["commit"], x["board"]["path"]))
    return [groups[k] for k in sorted(groups)], provenance


def expand_report_input(prior, linked, *, prior_input_sha256, linked_report_sha256):
    """Return a new report input; authenticate neither supplied digest nor source."""
    _require(type(prior) is dict and _oid(prior.get("base_brief_sha256"), 64)
             and _oid(prior.get("base_inventory_sha256"), 64)
             and _oid(prior_input_sha256, 64) and _oid(linked_report_sha256, 64)
             and type(prior.get("supplement_as_of")) is str, "invalid prior report binding")
    if "current_refresh" in prior:
        refresh = prior["current_refresh"]
        _require(type(refresh) is dict and refresh.get("base_inventory_sha256") == prior["base_inventory_sha256"], "prior refresh binding mismatch")
    p, s = prior["projection"], prior["supplement"]
    _require(type(s) is dict and s["schema"] == "company.mc.source-supplements/1"
             and s["base_brief_sha256"] == prior["base_brief_sha256"] and _oid(s["remote_report_sha256"], 64)
             and _same(s["local_summary"], p["summary"]), "invalid prior supplemental binding")
    registry = {c["project_id"]: c["label"] for c in p["cards"]}
    source_rows = [{k: c[k] for k in ("project_id", "label", "coverage", "source_commit", "counts")} for c in p["cards"]]
    _require(_same(project_brief_counts(registry=registry, observations=source_rows, expected_totals=p["summary"]), p), "prior local projection mismatch")
    old = s["projection"]
    old_rows = [r for c in old["cards"] for r in c["supplements"]]
    _require(all(r["source_report_sha256"] == s["remote_report_sha256"] for r in old_rows)
             and _same(project_source_supplements(registry=registry, observations=old_rows, expected_totals=old["summary"]), old), "prior supplemental projection mismatch")
    added, provenance = _linked_rows(linked, prior["supplement_as_of"], {c["label"]: c for c in p["cards"]}, old_rows)
    manifest = dict(schema="company.mc.linked-source-supplement-manifest/1",
                    base_brief_sha256=prior["base_brief_sha256"],base_inventory_sha256=prior["base_inventory_sha256"],
                    prior_input_sha256=prior_input_sha256,prior_remote_report_sha256=s["remote_report_sha256"],
                    linked_board_report_sha256=linked_report_sha256,prior_source_observations=copy.deepcopy(old_rows),
                    linked_board_provenance=provenance,linked_source_groups=copy.deepcopy(added),
                    actual_acceptance_verified=False,complete_company_coverage=False)
    binding = _digest(_json_bytes(manifest))
    expected = copy.deepcopy(old["summary"])
    for row in added:
        x = expected[PUBLIC_REMOTE]
        x["observed_projects"] += 1
        for k in _METRICS:
            value = row["counts"][k]
            if value is not None:
                old_count = x["counts"][k]
                x["counts"][k] = value if old_count is None else old_count + value
                x["known_observations"][k] += 1
    rebound = [dict(r, source_report_sha256=binding) for r in old_rows + added]
    expanded = project_source_supplements(registry=registry, observations=rebound, expected_totals=expected)
    out = copy.deepcopy(prior)
    out["supplement"]["remote_report_sha256"] = binding
    out["supplement"]["projection"] = expanded
    out["supplement"]["source_report_manifest"] = manifest
    return out


def _pairs(pairs):
    out = {}
    for k, v in pairs:
        _require(k not in out, "duplicate JSON field")
        out[k] = v
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prior", type=Path)
    parser.add_argument("linked", type=Path)
    a = parser.parse_args(argv)
    try:
        pb, lb = a.prior.read_bytes(), a.linked.read_bytes()
        prior, linked = (json.loads(x.decode("utf-8", "strict"), object_pairs_hook=_pairs) for x in (pb, lb))
        result = expand_report_input(prior, linked, prior_input_sha256=_digest(pb), linked_report_sha256=_digest(lb))
        sys.stdout.buffer.write(_json_bytes(result))
    except (OSError, UnicodeError, ValueError, KeyError, TypeError):
        print("Invalid linked-board expansion input; no report emitted.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
