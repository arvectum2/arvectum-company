import copy,json,tempfile,unittest
from datetime import timedelta
from pathlib import Path
from tests.test_company_mc_private_canonical_summary import fixture,PrivateCanonicalTests,NOW
from tests.test_company_mc_owner_sources_view import fixture as projects,build,wire,pin
from tools.company_mc_owner_private_canonical_view import render_summary,validate
from tools.company_mc_owner_p1_view import unavailable
from tools.company_mc_owner_server import read_owner_body

class OwnerPrivateCanonicalView(unittest.TestCase):
    def setUp(self):
        p,r=fixture();self.v=PrivateCanonicalTests().project(p,r)
    def test_dated_remote_and_local_separate_no_combined_count(self):
        h=render_summary(self.v,NOW,unavailable())
        self.assertIn("31 доске",h)
        self.assertIn("Arvectum Skills</strong> · 28/28",h);self.assertIn("Infrastructure</strong> · 3/3",h)
        self.assertIn("числа не складываются",h);self.assertIn("первый штатный локальный отчёт P1 пока ожидается",h)
        self.assertIn("Непрерывная актуальность удалённого main",h);self.assertNotIn("80 досок",h)
    def test_historical_and_invalid_current_authority(self):
        h=render_summary(self.v,NOW+timedelta(hours=31));self.assertIn("Исторический снимок",h)
        for mut in (lambda v:v.update(actual_acceptance_verified=True),lambda v:v["rows"][0].update(boards=29),lambda v:v["rows"][0].update(immutable_commit_verified=False)):
            v=copy.deepcopy(self.v);mut(v)
            with self.assertRaises(ValueError):validate(v,NOW)
    def test_optional_owner_pin_missing_is_not_missing_repo(self):
        with tempfile.TemporaryDirectory() as root:
            d=Path(root).resolve();d.chmod(0o700)
            def put(n,b):
                p=d/n;p.write_bytes(b);p.chmod(0o600)
            pr=wire(build(*projects()));put("owner-amc-projects.json",pr)
            cfg={"schema":"company.mc.owner-server-config/1","host":"owner.test.ts.net:9446","owner_login_sha256":"a"*64,"listen_port":18882,
                  "data_directory":str(d),"project_sha256":pin(pr),"awm_child_url":"https://owner.test.ts.net:9445/"}
            self.assertNotIn('id="amc-private-canonical"',read_owner_body(cfg,NOW).decode())
            raw=wire(self.v);put("owner-amc-private-canonical-summary.json",raw);cfg["project_private_canonical_sha256"]=pin(raw)
            h=read_owner_body(cfg,NOW).decode();self.assertIn("31 доске",h)
            put("owner-amc-private-canonical-summary.json",raw+b" ");h=read_owner_body(cfg,NOW).decode();self.assertIn("Это не означает отсутствие репозитория",h);self.assertNotIn("31 доске",h)

if __name__=="__main__":unittest.main()
