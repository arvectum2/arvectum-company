"""Add exactly two independently held, dated, public board re-observations."""
from datetime import datetime
import json
from tools.company_mc_owner_sources_view import (
    _decode, _require, _time, _hex, _byid, _false_fields, render_section,
)

_LABELS={"MAX2TG","Arvectum Work"}
_METRICS={"native_boards":"boards","open_markers":"open","unparsed_marker_rows":"unparsed"}


def build_reobserved_projection(*, projection_raw,projection_pin,supplement_raw,supplement_pin,
                                reobservation_raw,reobservation_pin,now):
    """Separate /2 contract: /1 accepted input and timestamps remain unchanged.

    Independently supplied exact pins are required; caller owns source custody
    and evidence acquisition. This only replaces two dated supplemental rows.
    No primary, acceptance, registry, watcher or historical source edits.
    """
    _require(type(now) is datetime and now.utcoffset() is not None,"explicit clock")
    p=_decode(projection_raw,projection_pin)
    old=_decode(supplement_raw,supplement_pin)
    rec=_decode(reobservation_raw,reobservation_pin)
    _require(p["schema"]=="company.mc.owner-project-sources-view/1"
             and old["schema"]=="company.amc.private-supplement-reconciliation/1"
             and old["primary_inventory_unchanged"] is True
             and old["prior_projection_unchanged"] is True,"original scope")
    render_section(p)
    _false_fields(old["projection"],("local_counts_modified","actual_acceptance_verified","complete_company_coverage"))
    _require(rec["schema"]=="company.amc.existing-public-supplements-reobservation/1"
             and rec["prior_supplement_sha256"]==supplement_pin
             and rec["source_scope"]=="same_existing_public_native_board"
             and rec["project_count"]==2 and rec["board_count"]==2,"re-observation scope")
    _false_fields(rec,("current_primary_modified","baseline_modified","delegated_roadmaps_read",
                       "automatic_collection_changed","actual_acceptance_verified","raw_text_retained"))
    registry=_byid(old["projection"]["cards"],23)
    rows={r["label"]:r for r in p["rows"]}
    _require(len(rows)==23 and set(rows)=={x["label"] for x in registry.values()},
             "original identity scope")
    # Bind the accepted view's old public report pin classifications and all
    # three old display metrics before altering anything.
    prior_fresh=old["new_current_source_report_sha256"]
    _require(_hex(prior_fresh,64),"original public report pin")
    prior_time=_time(old["as_of"],now)
    for card in registry.values():
        items=card["supplements"]; display=rows[card["label"]]["supplements"]
        _require(type(items) is list and len(items)==len(display),"prior supplement rows")
        for src,d in zip(items,display):
            _require(src["project_id"]==card["project_id"] and _hex(src["source_report_sha256"],64)
                and all(src["counts"][k]==d[v] for k,v in _METRICS.items()),"prior display metric binding")
            expected="recent_public" if src["source_report_sha256"]==prior_fresh else "retained_historical"
            _require(d["kind"]==expected and (d["at"]==prior_time.isoformat() if expected=="recent_public" else d["at"] is None),
                    "prior display clock binding")
    _require(type(rec["projects"]) is list and len(rec["projects"])==2,"re-observation rows")
    seen=set(); board_keys=set()
    for x in rec["projects"]:
        label=x["project_label"];pid=x["project_id"]
        _require(label in _LABELS and label not in seen and pid in registry
                 and registry[pid]["label"]==label and rows[label]["primary"] is None,
                 "unexpected re-observed project")
        seen.add(label)
        srcs=registry[pid]["supplements"]; displays=rows[label]["supplements"]
        _require(len(srcs)==len(displays)==1 and displays[0]["kind"]=="retained_historical",
                 "re-observation not historical public scope")
        src=srcs[0];d=displays[0]
        _require(src["source_scope"]=="public_remote_main_observed"
                 and src["source_id"]==x["source_id"] and src["source_commit"]==x["source_commit"]
                 and _hex(x["source_commit"],40) and _hex(x["head_receipt_sha256"],64)
                 and _hex(x["board_blob"],40) and _hex(x["board_sha256"],64)
                 and type(x["board_path"]) is str and x["board_path"].startswith("specs/")
                 and x["board_path"].endswith("/tasks.md")
                 and type(x["board_bytes"]) is int and x["board_bytes"]>0
                 and x["matches_prior_marker_counts"] is True,"re-observation source binding")
        _false_fields(x,("literal_definition_ids_recomputed","primary_promoted"))
        key=(x["source_id"],x["board_path"]);_require(key not in board_keys,"duplicate board")
        board_keys.add(key)
        _require(set(x["counts"])==set(_METRICS)
                 and all(type(x["counts"][k]) is int and x["counts"][k]>=0
                         and x["counts"][k]==src["counts"][k] for k in _METRICS)
                 and x["counts"]["native_boards"]==1,"re-observation count binding")
        observed=_time(x["observed_at"],now)
        _require(_time(x["head_observed_at"],now)<=observed and prior_time<=observed,
                 "re-observation clock regression")
        d["kind"]="recent_public";d["at"]=observed.isoformat()
    _require(seen==_LABELS,"re-observed identity set")
    p["schema"]="company.mc.owner-project-sources-view/2"
    p["recent_public_supplements"]=9
    p["historical_supplements"]=1
    render_section(p)
    return p
