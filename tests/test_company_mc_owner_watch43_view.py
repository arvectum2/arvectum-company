import copy,json,tempfile,unittest
from datetime import timedelta
from pathlib import Path
from tests.test_company_mc_watch_pair import fixture,WHEN,BASE,ADD
from tools.owner_status_watch import BASELINE_SHA256
from tools.source_watch_scope_r2 import ADDENDUM_SHA256
from tools.company_mc_watch_pair import publish_pair
from tools.company_mc_owner_watch43 import publish_display,FILENAME
from tools.company_mc_owner_watch43_view import read_expanded_view,render_expanded_view,POLICY_SCHEMA,unavailable

class OwnerWatch43View(unittest.TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
    r=Path(self.tmp.name).resolve();self.root=r/"producer";self.old=r/"legacy"
    self.exp=self.root/"expanded-reports";self.pair=self.root/"pair-receipts";self.side=self.root/"consumer-preview"
    for d in (self.root,self.old,self.exp,self.pair,self.side):d.mkdir(mode=0o700)
    self.policy={"schema":POLICY_SCHEMA,"source_root":str(self.root),"legacy_directory":str(self.old),"baseline_sha256":BASELINE_SHA256,"addendum_sha256":ADDENDUM_SHA256}
 def view(self,now=WHEN):return read_expanded_view(self.policy,BASE,ADD,now)
 def pair_create(self):
    a,b,*_=fixture();publish_pair(self.old,self.exp,self.pair,a,b,BASE,ADD,WHEN)
 def publish(self,now=WHEN,**kwargs):return publish_display(self.side,self.old,self.exp,self.pair,BASE,ADD,now,**kwargs)
 def test_missing_sidecar_or_pair_not_current(self):
    self.assertEqual(self.view(),unavailable())
    self.assertIn("Ожидается первый подтверждённый",render_expanded_view(self.view(),WHEN))
    self.pair_create()
    self.assertEqual(self.view(),unavailable()) # sealed reports alone not enough
 def test_real_pair_exactly_seven_added_projects(self):
    self.pair_create();self.publish();v=self.view()
    self.assertEqual(v["state"],"OBSERVED");self.assertEqual(len(v["rows"]),7)
    self.assertEqual(sum(r["added_refs"] for r in v["rows"]),8)
    html=render_expanded_view(v,WHEN)
    self.assertIn("22 проекта / 43 источника",html)
    self.assertIn("Исходный охват:",html);self.assertIn("Расширенный охват:",html)
 def test_forged_sidecar_cannot_change_real_signals(self):
    self.pair_create();self.publish()
    p=self.side/FILENAME;q=json.loads(p.read_bytes())
    row=next(x for x in q["last_snapshot"]["projects"] if x["added_refs"]>0)
    row["expanded_signal"]="incomplete_source_evidence" if row["expanded_signal"]!="incomplete_source_evidence" else "observed_source_unchanged"
    # Independent pair binding, not shape-only authority.
    p.write_text(json.dumps(q))
    v=self.view();self.assertEqual(v["state"],"UNAVAILABLE");self.assertEqual(v["rows"],[])
 def test_failed_attempt_never_promotes_old_pair(self):
    self.pair_create();self.publish();later=WHEN+timedelta(hours=1)
    self.publish(later,minimum_observed_at=WHEN+timedelta(seconds=1))
    v=self.view(later);self.assertEqual(v["state"],"UNAVAILABLE");self.assertIsNotNone(v["scanned_at"]);self.assertEqual(v["rows"],[])
    html=render_expanded_view(v,later);self.assertIn("Последняя подтверждённая дата:",html);self.assertNotIn("Расширенный охват:",html)
    next(self.pair.glob("*.json")).unlink();self.assertIsNone(self.view(later)["scanned_at"])
 def test_stale_pair_only_historical_date(self):
    self.pair_create();self.publish();later=WHEN+timedelta(hours=31)
    v=self.view(later);self.assertEqual(v["state"],"STALE");self.assertEqual(v["rows"],[])
    self.assertIn("устарело",render_expanded_view(v,later))
 def test_pinned_policy_and_private_file(self):
    self.pair_create();self.publish();p=self.side/FILENAME;p.chmod(0o644);self.assertEqual(self.view(),unavailable())
    bad=dict(self.policy,baseline_sha256="a"*64)
    with self.assertRaises(ValueError):read_expanded_view(bad,BASE,ADD,WHEN)
 def test_optional_owner_server_scope_missing_or_real_without_auth_change(self):
    from tests.test_company_mc_owner_sources_view import build,fixture as projects,wire,pin
    from tools.company_mc_owner_server import read_owner_body,config_from
    from tools.company_mc_owner_home import render_amc_home
    d=Path(self.tmp.name).resolve()/"owner";d.mkdir(mode=0o700)
    def put(n,b):
        p=d/n;p.write_bytes(b);p.chmod(0o600)
    projection=build(*projects());raw=wire(projection);put("owner-amc-projects.json",raw)
    cfg={"schema":"company.mc.owner-server-config/1","host":"owner.test.ts.net:9446","owner_login_sha256":"a"*64,"listen_port":18882,
         "data_directory":str(d),"project_sha256":pin(raw),"awm_child_url":"https://owner.test.ts.net:9445/"}
    self.assertEqual(read_owner_body(cfg,WHEN),render_amc_home(projection,cfg["awm_child_url"],now=WHEN).encode())
    pol=wire(self.policy);put("owner-amc-watch43-policy.json",pol);put("owner-amc-watch43-baseline.json",BASE);put("owner-amc-watch43-addendum.json",ADD)
    cfg["project_watch43_policy_sha256"]=pin(pol);put("owner-amc-config.json",wire(cfg))
    self.assertEqual(config_from(d),cfg)
    result=read_owner_body(cfg,WHEN).decode();self.assertIn("Ожидается первый подтверждённый",result)
    self.pair_create();self.publish();result=read_owner_body(cfg,WHEN).decode();self.assertIn("22 проекта / 43 источника",result)
    put("owner-amc-watch43-addendum.json",ADD+b" ");result=read_owner_body(cfg,WHEN).decode();self.assertIn("Ожидается первый подтверждённый",result);self.assertNotIn("Последнее парное наблюдение",result)
    self.assertIn(cfg["awm_child_url"],result)
if __name__=="__main__":unittest.main()
