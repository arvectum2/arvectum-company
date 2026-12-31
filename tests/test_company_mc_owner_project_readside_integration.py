"""Exact read-only project layers coexist with finite owner UI in one canonical import graph."""
import tempfile,unittest
from pathlib import Path
from datetime import timedelta
from unittest.mock import patch
from tests.test_company_mc_owner_sources_view import fixture as projects,build,wire,pin
from tests.test_company_mc_watch_pair import fixture as pair,WHEN,BASE,ADD
from tests import test_company_mc_private_canonical_summary as private_fixture_module
from tests.test_company_mc_private_canonical_summary import fixture as private_fixture,NOW
from tests.test_company_mc_dtr_active_shortlist import wire as dtr_wire,parse,row
from tools.company_mc_owner_watch43_view import POLICY_SCHEMA
from tools.company_mc_watch_pair import publish_pair
from tools.company_mc_owner_watch43 import publish_display
from tools.owner_status_watch import BASELINE_SHA256
from tools.source_watch_scope_r2 import ADDENDUM_SHA256
from tools.company_mc_owner_server import config_from,read_owner_body

class ProjectReadsideIntegration(unittest.TestCase):
    def test_pinned_pair_private_and_unavailable_p1_with_finite(self):
        p=build(*projects());pf,rv=private_fixture();remote=private_fixture_module.PrivateCanonicalTests().project(pf,rv)
        obs=NOW-timedelta(minutes=1)
        d,b=dtr_wire([row(published_utc=(obs-timedelta(days=2)).isoformat(),deadline_utc=(obs+timedelta(days=3)).isoformat())],at=obs)
        finite={'state':'DATED_ONLY','observed_at_utc':obs.isoformat(),'coverage':{'verified':2,'pending':1,'missing':13,'documents':14},'archive':parse(d,b,NOW)}
        with tempfile.TemporaryDirectory() as t:
            root=Path(t).resolve();root.chmod(0o700)
            data=root/'owner';producer=root/'producer';old=root/'legacy';exp=producer/'expanded-reports';pairs=producer/'pair-receipts';side=producer/'consumer-preview'
            for directory in (data,producer,old,exp,pairs,side):directory.mkdir(mode=0o700)
            def put(name,raw):
                q=data/name;q.write_bytes(raw);q.chmod(0o600);return pin(raw)
            policy={'schema':POLICY_SCHEMA,'source_root':str(producer),'legacy_directory':str(old),'baseline_sha256':BASELINE_SHA256,'addendum_sha256':ADDENDUM_SHA256}
            a,b,*_=pair();publish_pair(old,exp,pairs,a,b,BASE,ADD,WHEN);publish_display(side,old,exp,pairs,BASE,ADD,WHEN)
            put('owner-amc-watch43-baseline.json',BASE);put('owner-amc-watch43-addendum.json',ADD)
            cfg={'schema':'company.mc.owner-server-config/1','host':'owner.test.ts.net:9446','owner_login_sha256':'a'*64,'listen_port':18882,'data_directory':str(data),'project_sha256':put('owner-amc-projects.json',wire(p)),'awm_child_url':'https://owner.test.ts.net:9445/','project_watch43_policy_sha256':put('owner-amc-watch43-policy.json',wire(policy)),'project_private_canonical_sha256':put('owner-amc-private-canonical-summary.json',wire(remote)),'project_p1_view_policy_sha256':'f'*64,'dtr_finite_policy_sha256':put('owner-amc-dtr-finite-policy.json',wire({'fixture':True}))}
            put('owner-amc-config.json',wire(cfg));self.assertEqual(config_from(data),cfg)
            with patch('tools.company_mc_dtr_finite.read_finite',return_value=finite):
                h=read_owner_body(cfg,NOW).decode();self.assertIn('22 проекта / 43 источника',h);self.assertIn('31 доске',h);self.assertIn('Ожидается первый штатный подтверждённый локальный отчёт',h);self.assertIn('числа не складываются',h)
                for marker in ('id="amc-project-review-index"','data-amc-finite-observation="dated"','2/16 групп','Закупки · Сионика',cfg['awm_child_url']):self.assertIn(marker,h)
                put('owner-amc-watch43-addendum.json',ADD+b' ');put('owner-amc-private-canonical-summary.json',wire(remote)+b' ')
                h=read_owner_body(cfg,NOW).decode();self.assertNotIn('22 проекта / 43 источника',h);self.assertNotIn('31 доске',h);self.assertIn('Это не означает отсутствие репозитория',h);self.assertIn('2/16 групп',h)

if __name__=='__main__':unittest.main()
