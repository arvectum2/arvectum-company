"""Synthetic legacy watch receipt tests. No external transport."""
from copy import deepcopy
from datetime import datetime,timedelta,timezone
from pathlib import Path
import hashlib,json,tempfile,unittest
from tools.company_mc_owner_project_watch import (
  projection,read_latest,publish_project_watch,validate_watch,watcher_labels,FNAME
)
from tools.company_mc_owner_sources_view import render_section
from tools.company_mc_owner_home import render_amc_home
from tools.owner_status_watch import BASELINE_PATH,load_baseline_bytes,collect_evidence,handled_by_collector
from tests.test_company_mc_owner_sources_view import fixture,build

T=datetime(2026,12,27,14,tzinfo=timezone.utc)

def raw(r):return (json.dumps(r,indent=2,ensure_ascii=False,sort_keys=True)+"\n").encode()
def filename(r):return 'company-source-watch-'+datetime.fromisoformat(r['scanned_at']).strftime('%Y%m%dT%H%M%S%fZ')+'.json'
BASE=(Path(__file__).resolve().parents[1]/BASELINE_PATH).read_bytes()
def f():
    baseline=load_baseline_bytes(BASE)
    refs=[r for v in baseline["project_details"].values() for r in v["source_refs"]
          if r["scope"]=="canonical_commit" and not handled_by_collector(r)]
    heads={r["repo"]:r["ref"] for r in refs}
    def fetch(route):
        repo=route.split("/")[3]
        if route.endswith("/branches/main"):return {"commit":{"sha":heads[repo]}}
        return {"status":"ahead","ahead_by":1,"files":[{"filename":"unrelated-fixture","status":"modified"}]}
    r=collect_evidence(baseline,fetch,now=T-timedelta(hours=1))
    labels={p["project"] for p in r["projects"]}|{"AWM"}
    return r,labels
def save(d,r):
    p=d/filename(r);p.write_bytes(raw(r));p.chmod(0o600);return p

class WatchProject(unittest.TestCase):
    def test_exact_legacy_scope_and_true_clock(self):
        r,labels=f();v=projection(raw(r),BASE,filename(r),labels,T)
        self.assertEqual(set(x["label"] for x in v["projects"]),labels-{"AWM"})
        self.assertEqual(v["last_observed_at"],datetime.fromisoformat(r["scanned_at"]).isoformat())
        self.assertEqual(v["last_report_sha256"],hashlib.sha256(raw(r)).hexdigest())
        self.assertFalse(v["business_stage_updated"])
        for mutate in (lambda x:x["projects"][0]["observations"][0].update(path="fake/tasks.md"),
            lambda x:x["projects"][0].update(previous_business_stage="invented"),
            lambda x:x.update(automatic_approval=True)):
            q=deepcopy(r);mutate(q)
            with self.assertRaises(ValueError):projection(raw(q),BASE,filename(q),labels,T)
        with self.assertRaises(ValueError):projection(raw(r),BASE+b" ",filename(r),labels,T)
        with self.assertRaises(ValueError):projection(raw(r),BASE,"company-source-watch-20261226T130000000000Z.json",labels,T)

    def test_monotonic_latest_missing_and_recovery(self):
        r,labels=f()
        with tempfile.TemporaryDirectory() as x,tempfile.TemporaryDirectory() as y:
            reports,output=Path(x).resolve(),Path(y).resolve();reports.chmod(0o700);output.chmod(0o700)
            old=deepcopy(r);old["scanned_at"]=(datetime.fromisoformat(r["scanned_at"])-timedelta(days=1)).isoformat()
            save(reports,old);latest=save(reports,r)
            self.assertEqual(publish_project_watch(output,reports,BASE,labels,T),"WRITTEN")
            q=output/FNAME;before=q.read_bytes();v=json.loads(before)
            self.assertEqual(v["state"],"OBSERVED")
            self.assertEqual(publish_project_watch(output,reports,BASE,labels,T),"UNCHANGED")
            self.assertEqual(q.read_bytes(),before)
            latest.unlink()
            self.assertEqual(publish_project_watch(output,reports,BASE,labels,T),"WRITTEN")
            w=json.loads(q.read_bytes());self.assertEqual(w["state"],"UNAVAILABLE")
            self.assertEqual(w["last_observed_at"],v["last_observed_at"]);self.assertEqual(w["projects"],[])
            save(reports,r)
            self.assertEqual(publish_project_watch(output,reports,BASE,labels,T),"WRITTEN")
            self.assertEqual(json.loads(q.read_bytes()),v)
            newer=deepcopy(r);newer["scanned_at"]=(datetime.fromisoformat(r["scanned_at"])+timedelta(minutes=10)).isoformat()
            p=save(reports,newer);p.chmod(0o644)
            self.assertEqual(publish_project_watch(output,reports,BASE,labels,T),"WRITTEN")
            self.assertEqual(json.loads(q.read_bytes())["state"],"UNAVAILABLE")
            p.chmod(0o600);self.assertEqual(publish_project_watch(output,reports,BASE,labels,T),"WRITTEN")
            self.assertEqual(json.loads(q.read_bytes())["last_observed_at"],newer["scanned_at"])

    def test_same_time_different_report_digest_rejected(self):
        r,labels=f()
        with tempfile.TemporaryDirectory() as x,tempfile.TemporaryDirectory() as y:
            reports,output=Path(x).resolve(),Path(y).resolve();reports.chmod(0o700);output.chmod(0o700)
            save(reports,r);publish_project_watch(output,reports,BASE,labels,T)
            prior=json.loads((output/FNAME).read_bytes())
            changed=deepcopy(r);changed["notes"].append("Different admitted note")
            save(reports,changed)
            self.assertEqual(publish_project_watch(output,reports,BASE,labels,T),"WRITTEN")
            q=json.loads((output/FNAME).read_bytes());self.assertEqual(q["state"],"UNAVAILABLE")
            self.assertEqual(q["last_report_sha256"],prior["last_report_sha256"])

    def test_display_only_adds_source_signal_no_retiming(self):
        r,labels=f();v=projection(raw(r),BASE,filename(r),labels,T)
        old,o,s,public=fixture();p=build(old,o,s,public)
        for row,label in zip(p["rows"],sorted(labels)):row["label"]=label
        before=deepcopy(p)
        old_page=render_amc_home(p,now=T)
        body=render_amc_home(p,project_watch=v,now=T)
        self.assertEqual(p,before)
        self.assertIn("Автоматическая сверка источника",body)
        self.assertIn("Последняя автоматическая сверка источников:",body)
        self.assertIn("22 проекта / 35",body)
        self.assertIn("AWM — отдельный контур.",body)
        incomplete=next(x for x in v["projects"] if x["signal"]!="observed_source_unchanged")
        from tools.company_mc_owner_project_watch import SIGNALS
        self.assertIn('<span class="amc-tag amc-muted">'+SIGNALS[incomplete["signal"]]+'</span>',body)
        self.assertNotIn("Автоматическая сверка источника",old_page)
        self.assertIn("датированный снимок",body)
        self.assertEqual(watcher_labels(p),labels)
        stale=render_amc_home(p,project_watch=v,now=T+timedelta(hours=31))
        self.assertIn("Автоматическая сверка источников устарела",stale)
        self.assertIn("Историческая сверка:",stale)
        self.assertIn("27.12",stale)
        self.assertEqual(p,before)

if __name__=="__main__":unittest.main()
