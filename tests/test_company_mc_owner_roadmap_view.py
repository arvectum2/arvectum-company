import copy,json,tempfile,unittest
from pathlib import Path
from tests.test_company_mc_owner_roadmap_tasks import fixture,raw,NOW
from tests.test_company_mc_owner_sources_view import build,fixture as projects,wire,pin
from tools.company_mc_owner_roadmap_tasks import build_roadmap_tasks
from tools.company_mc_owner_roadmap_view import render_roadmap_section,POLICY_SCHEMA,validate_policy
from tools.company_mc_owner_server import config_from,read_owner_body
from tools.company_mc_owner_home import render_amc_home

class RoadmapView(unittest.TestCase):
    def test_compact_table_labels_and_escaping(self):
        j=fixture();j["tasks"][0]["description"]="Test <script>text</script>."
        b,l,r=raw(j);v=build_roadmap_tasks(b,l,r,NOW)
        section=render_roadmap_section(v,NOW)
        self.assertIn('<details><summary>Дорожная карта AMC · 21 задача</summary>',section)
        self.assertIn('открытых отметок 21',section)
        self.assertEqual(section.count("Фактическая готовность: не оценена."),21)
        self.assertNotIn('<script>text</script>',section);self.assertIn('&lt;script&gt;',section)
        self.assertIn('MC-T020',section);self.assertIn('14:00 МСК',section)
        q=copy.deepcopy(v);q["rows"][0]["actual_operational_readiness"]="READY"
        with self.assertRaises(ValueError):render_roadmap_section(q,NOW)
    def test_pinned_source_and_unavailable_state(self):
        b,l,r=raw(fixture());v=build_roadmap_tasks(b,l,r,NOW)
        data={"owner-amc-roadmap-board.md":b,"owner-amc-roadmap-ledger.json":l,"owner-amc-roadmap-receipt.json":wire(r),"owner-amc-roadmap-projection.json":wire(v)}
        policy=wire({"schema":POLICY_SCHEMA,"files":{k:pin(x) for k,x in data.items()}})
        proj=build(*projects());praw=wire(proj)
        with tempfile.TemporaryDirectory() as root:
            d=Path(root).resolve();d.chmod(0o700)
            def put(k,raw):
                p=d/k;p.write_bytes(raw);p.chmod(0o600)
            for k,bb in data.items():put(k,bb)
            put("owner-amc-projects.json",praw);put("owner-amc-roadmap-policy.json",policy)
            config={"schema":"company.mc.owner-server-config/1","host":"owner.test.ts.net:9446","owner_login_sha256":"a"*64,"listen_port":18882,
                    "data_directory":str(d),"project_sha256":pin(praw),"awm_child_url":"https://owner.test.ts.net:9445/"}
            self.assertEqual(read_owner_body(config,NOW),render_amc_home(proj,config["awm_child_url"],now=NOW).encode())
            cfg=dict(config,project_roadmap_policy_sha256=pin(policy));put("owner-amc-config.json",wire(cfg))
            self.assertEqual(config_from(d),cfg)
            result=read_owner_body(cfg,NOW).decode()
            self.assertEqual(result.count("Фактическая готовность: не оценена."),21)
            self.assertIn('href="#amc-roadmap"',result)
            put("owner-amc-roadmap-board.md",b+b"\n")
            missing=read_owner_body(cfg,NOW).decode()
            self.assertIn('Датированный',missing)
            self.assertNotIn('открытых отметок 21',missing)
            self.assertNotIn('Фактическая готовность: не оценена.',missing)
            self.assertIn(config["awm_child_url"],missing)
    def test_policy_requires_all_fixed_paths(self):
        with self.assertRaises(ValueError):validate_policy({"schema":POLICY_SCHEMA,"files":{"../../fake":"a"*64}})
if __name__=="__main__":unittest.main()
