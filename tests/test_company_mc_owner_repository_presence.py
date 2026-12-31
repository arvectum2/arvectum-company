import copy,json,tempfile,unittest
from pathlib import Path
from tests.test_company_mc_owner_sources_view import fixture,build,T,wire,pin
from tools.company_mc_owner_repository_presence import SCHEMA,validate,render_section
from tools.company_mc_owner_server import config_from,read_owner_body

def project_fixture():
    p=build(*fixture());p["rows"][-1]["label"]="AWM";return p

def presence_fixture(p):
    rows=[];nextra=0
    for r in p["rows"]:
        label=r["label"];added=0;scope="LEGACY35"
        if label=="AWM":scope="SEPARATE_AWM"
        elif nextra<7:
            added=2 if nextra==0 else 1;nextra+=1;scope="LEGACY35_PLUS43_AWAITING_PAIR"
        rows.append(dict(label=label,project_id="review-project:"+json.dumps(label,ensure_ascii=False),repository_presence="CONFIRMED_PRESENT",
                         source_basis="PUBLIC_REMOTE_MAIN",source_observed_at_utc=T.isoformat(),watcher_scope=scope,expanded_refs_added=added,
                         next_read_route="SEPARATE_AWM_READ" if label=="AWM" else "EXISTING_PUBLIC_READ",
                         primary_observation_available=r["primary"] is not None,current_milestone_status="UNKNOWN_NOT_ASSESSED"))
    return dict(schema=SCHEMA,observed_at_utc=T.isoformat(),source_registry_sha256="a"*64,rows=rows,
                actual_acceptance_verified=False,execution_authorized=False,current_milestone_status_inferred=False)

class RepositoryPresenceTest(unittest.TestCase):
    def setUp(self):self.p=project_fixture();self.v=presence_fixture(self.p)
    def test_repo_present_without_task_status_is_not_missing(self):
        validate(self.v,self.p,T);h=render_section(self.v,self.p,T)
        self.assertIn("23/23 подтверждено",h)
        label=next(r["label"] for r in self.p["rows"] if not (r["primary"] or r["local_pilot"] or r["supplements"]) and r["label"]!="AWM")
        x=h.split("<strong>"+label+"</strong>",1)[1].split("</li>",1)[0]
        self.assertIn("Репозиторий подтверждён",x);self.assertIn("Датированная сверка задач не подтверждена",x)
        self.assertNotIn("Привязка к репозиторию пока не подтверждена",x)
        row=next(r for r in self.v["rows"] if r["label"]==label)
        row.update(repository_presence="UNLINKED",source_basis="NONE",source_observed_at_utc=None,next_read_route="NO_CONFIRMED_ROUTE")
        changed=render_section(self.v,self.p,T)
        self.assertIn("22/23 подтверждено",changed)
        x=changed.split("<strong>"+label+"</strong>",1)[1].split("</li>",1)[0]
        self.assertIn("Привязка к репозиторию пока не подтверждена",x);self.assertNotIn("Репозиторий подтверждён",x)
        self.assertIn("Датированная сверка задач не подтверждена",x)
        self.assertNotIn("репозиторий отсутствует",x)
    def test_no_task_ready_promotion_or_scope_drift(self):
        for mutate in (lambda v:v["rows"][0].update(current_milestone_status="READY"),lambda v:v["rows"][0].update(project_id="wrong"),
                       lambda v:v["rows"][0].update(primary_observation_available=not v["rows"][0]["primary_observation_available"]),
                       lambda v:v["rows"][0].update(expanded_refs_added=0),lambda v:v["rows"].pop(),
                       lambda v:v.update(current_milestone_status_inferred=True)):
            v=copy.deepcopy(self.v);mutate(v)
            with self.assertRaises(ValueError):validate(v,self.p,T)
    def test_isolated_git_distinct_from_canonical_main(self):
        self.v["rows"][0].update(source_basis="ISOLATED_REVIEW",next_read_route="LOCAL_GIT_READ")
        h=render_section(self.v,self.p,T)
        self.assertIn("Локальный изолированный Git",h)
        self.assertIn("не актуальный канонический main",h)
    def test_owner_server_fixed_pin_and_missing_state(self):
        with tempfile.TemporaryDirectory() as root:
            d=Path(root).resolve();d.chmod(0o700)
            def put(n,b):
                p=d/n;p.write_bytes(b);p.chmod(0o600)
            project_raw=wire(self.p);put("owner-amc-projects.json",project_raw)
            config={"schema":"company.mc.owner-server-config/1","host":"owner.test.ts.net:9446","owner_login_sha256":"a"*64,"listen_port":18882,
                    "data_directory":str(d),"project_sha256":pin(project_raw),"awm_child_url":"https://owner.test.ts.net:9445/"}
            before=read_owner_body(config,T).decode();self.assertNotIn('id="amc-repository-presence"',before)
            vraw=wire(self.v);put("owner-amc-repository-presence.json",vraw)
            config["project_repository_presence_sha256"]=pin(vraw);put("owner-amc-config.json",wire(config))
            self.assertEqual(config_from(d),config)
            yes=read_owner_body(config,T).decode();self.assertIn("23/23 подтверждено",yes)
            put("owner-amc-repository-presence.json",vraw+b" ")
            no=read_owner_body(config,T).decode();self.assertIn("сверка связей с репозиториями не подтверждена",no)
            self.assertNotIn("23/23 подтверждено",no);self.assertIn(config["awm_child_url"],no)

if __name__=="__main__":unittest.main()
