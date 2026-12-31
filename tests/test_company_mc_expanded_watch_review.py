"""Offline exact public proposal scope and unchanged legacy contract."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import unittest

from tools.owner_status_watch import BASELINE_PATH, load_baseline_bytes, collect_evidence, handled_by_collector
from tools.source_watch_scope_r2 import (
    ADDENDUM_PATH, ADDENDUM_SHA256, REPORT_SCHEMA, SCOPE_STATE,
    expanded_baseline, collect_expanded_review,
)
from tools.company_mc_expanded_watch_review import sanitize_expanded_watch_review, SUMMARY_SCHEMA
from tools.company_mc_source_watch_summary import sanitize_source_watch_summary
from collections import Counter

HERE=Path(__file__).resolve().parents[1]
BASE=(HERE/BASELINE_PATH).read_bytes()
ADD=(HERE/ADDENDUM_PATH).read_bytes()
WHEN=datetime(2026,12,27,13,0,tzinfo=timezone.utc)
ASSESS=WHEN.isoformat()


def digest(value):
    return hashlib.sha256((json.dumps(value,sort_keys=True,indent=2,ensure_ascii=False)+"\n").encode()).hexdigest()


def source_fixture(expanded=True):
    b=expanded_baseline(BASE,ADD) if expanded else load_baseline_bytes(BASE)
    refs=[r for v in b["project_details"].values() for r in v["source_refs"]
          if r["scope"]=="canonical_commit" and not handled_by_collector(r)]
    heads={r["repo"]:r["ref"] for r in refs}
    requests=[]
    def fetch(route):
        requests.append(route)
        repo=route.split("/")[3]
        if route.endswith("/branches/main"):
            return {"commit":{"sha":heads[repo]}}
        return {"status":"ahead","ahead_by":1,"files":[{"filename":"unrelated-fixture","status":"modified"}]}
    report=collect_expanded_review(BASE,ADD,fetch,now=WHEN) if expanded else collect_evidence(b,fetch,now=WHEN)
    return report,requests


def sanitize(r):
    return sanitize_expanded_watch_review(r,digest(r),ASSESS,baseline_raw=BASE,addendum_raw=ADD)


class ExpandedWatch(unittest.TestCase):
    def test_additive_refs_and_legacy_baseline_unchanged(self):
        old=load_baseline_bytes(BASE);new=expanded_baseline(BASE,ADD)
        self.assertEqual(len(old["project_details"]),22)
        self.assertEqual(set(new["project_details"]),set(old["project_details"]))
        changes=[]
        for name,entry in old["project_details"].items():
            current=new["project_details"][name]
            self.assertEqual(entry["stage"],current["stage"])
            self.assertEqual(entry["source_refs"],current["source_refs"][:len(entry["source_refs"])])
            if current!=entry:changes.append(name)
        self.assertEqual(len(changes),7)
        for field in ("counts","source","as_of"):self.assertEqual(old[field],new[field])
        self.assertEqual(sum(len(x["source_refs"]) for x in new["project_details"].values()),43)

    def test_exact_pin_and_no_transport_on_reject(self):
        for base,add in ((BASE+b" ",ADD),(BASE,ADD+b" "),(BASE,None)):
            with self.subTest(base=len(base),add=type(add)),self.assertRaises(ValueError):
                collect_expanded_review(base,add,self.fail,now=WHEN)

    def test_summary_and_no_authority(self):
        r,calls=source_fixture()
        s=sanitize(r)
        self.assertEqual((r["schema"],s["schema"]),(REPORT_SCHEMA,SUMMARY_SCHEMA))
        self.assertEqual(s["scope_state"],SCOPE_STATE)
        self.assertEqual(s["scope_addendum_sha256"],ADDENDUM_SHA256)
        self.assertEqual(s["report_sha256"],digest(r))
        self.assertEqual((s["coverage"]["projects"],s["coverage"]["source_refs"],
                          s["coverage"]["os_exact_paths_delegated"]),(22,43,5))
        self.assertEqual(sum(s["coverage"]["review_signals"].values()),22)
        self.assertFalse(s["actual_acceptance_verified"])
        self.assertFalse(s["automatic_approval"])
        self.assertFalse(s["business_stage_updated"])
        self.assertNotIn("observations",s)
        self.assertEqual(len({x for x in calls if x.endswith("/branches/main")}),14)

    def test_legacy_and_expanded_schemas_never_interchange(self):
        legacy,_=source_fixture(expanded=False)
        new,_=source_fixture()
        self.assertEqual(sanitize_source_watch_summary(legacy,digest(legacy),ASSESS)["coverage"]["source_refs"],35)
        with self.assertRaises(ValueError):sanitize(legacy)
        with self.assertRaises(ValueError):sanitize_source_watch_summary(new,digest(new),ASSESS)
        stripped=deepcopy(new)
        stripped.pop("scope_addendum_sha256");stripped.pop("scope_state")
        stripped["schema"]=legacy["schema"]
        with self.assertRaises(ValueError):sanitize_source_watch_summary(stripped,digest(stripped),ASSESS)

    def test_identity_mutations_rejected_even_with_recomputed_digest(self):
        cases=(
            lambda r:r["projects"][0].update(project="fixture phantom project"),
            lambda r:r["projects"][0].update(previous_business_stage="fixture invented status"),
            lambda r:r["projects"][0]["observations"][0].update(path="fixture/other/tasks.md"),
            lambda r:r.update(scope_addendum_sha256="0"*64),
            lambda r:r.update(scope_state="approved"),
            lambda r:r["coverage"].update(source_refs=35),
            lambda r:r.update(automatic_approval=True),
        )
        for mutate in cases:
            r,_=source_fixture();mutate(r)
            with self.subTest(mutation=str(mutate)),self.assertRaises(ValueError):sanitize(r)

    def test_changed_public_source_is_review_signal_not_task_count(self):
        b=expanded_baseline(BASE,ADD)
        refs=[r for v in b["project_details"].values() for r in v["source_refs"]
              if r["scope"]=="canonical_commit" and not handled_by_collector(r)]
        heads={r["repo"]:r["ref"] for r in refs}
        repo="arvectum-tools";head="f"*40;path="core/docs/specs/001-portfolio-roadmap-traceability/tasks.md"
        heads[repo]=head
        def fetch(route):
            r=route.split("/")[3]
            if route.endswith("/branches/main"):return {"commit":{"sha":heads[r]}}
            return {"status":"ahead","ahead_by":1,"files":[{"filename":path,"status":"modified"}] if r==repo else []}
        report=collect_expanded_review(BASE,ADD,fetch,now=WHEN)
        out=sanitize(report)
        target=next(x for x in report["projects"] if x["project"]=="Arvectum Tools")
        self.assertEqual(target["review_signal"],"changed_source_review_required")
        self.assertEqual(out["coverage"]["review_signals"]["changed_source_review_required"],1)
        self.assertFalse(out["actual_acceptance_verified"])
        self.assertIsNone(target["proposed_business_status"])

if __name__ == "__main__":
    unittest.main()
