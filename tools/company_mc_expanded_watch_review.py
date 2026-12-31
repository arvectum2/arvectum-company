"""Explicit 43-ref review projection, separate from the legacy summary contract."""
import hashlib
import json

from tools.company_mc_source_watch_summary import _sanitize
from tools.source_watch_scope_r2 import (
    expanded_baseline, REPORT_SCHEMA, ADDENDUM_SHA256, SCOPE_STATE,
)

SUMMARY_SCHEMA = "company.mc.expanded-source-watch-review-summary/2"


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _wire(report):
    return json.dumps(report,indent=2,ensure_ascii=False,sort_keys=True).encode("utf-8")+b"\n"


def sanitize_expanded_watch_review(report, report_sha256, assessed_at,
                                  *, baseline_raw, addendum_raw):
    """Exact expanded candidate inputs only. No auth or business promotion."""
    base=expanded_baseline(baseline_raw,addendum_raw)
    _check(type(report) is dict and report.get("schema")==REPORT_SCHEMA
           and report.get("scope_addendum_sha256")==ADDENDUM_SHA256
           and report.get("scope_state")==SCOPE_STATE
           and type(report_sha256) is str and hashlib.sha256(_wire(report)).hexdigest()==report_sha256,
           "unbound expanded report envelope")
    internal=dict(report)
    del internal["scope_addendum_sha256"]
    del internal["scope_state"]
    internal["schema"]="arvectum.company.project-source-watch-report/1"
    # Reuse existing report integrity and no-authority checks. The expanded
    # digest is independently checked above, never exposed as a legacy pin.
    output=_sanitize(internal,hashlib.sha256(_wire(internal)).hexdigest(),assessed_at,nrefs=43)
    expected=base["project_details"]
    observed={p["project"]:p for p in report["projects"]}
    _check(set(observed)==set(expected),"expanded project identity mismatch")
    for name,entry in expected.items():
        row=observed[name]
        pinned={(r["repo"],r["path"],r["scope"],r["ref"]) for r in entry["source_refs"]}
        seen={(r["repo"],r["path"],r["scope"],r["baseline_ref"]) for r in row["observations"]}
        _check(pinned==seen and row["previous_business_stage"]==entry["stage"],
               "expanded source identity or historic business stage mismatch")
    output.update(schema=SUMMARY_SCHEMA,source_schema=REPORT_SCHEMA,
                  report_sha256=report_sha256,scope_addendum_sha256=ADDENDUM_SHA256,
                  scope_state=SCOPE_STATE)
    return output
