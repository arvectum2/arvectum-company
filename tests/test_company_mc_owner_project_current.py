"""Combined private pilot sidecar monotonicity and dated fallback."""
import hashlib,json,tempfile,unittest
from datetime import datetime,timedelta
from pathlib import Path
from tests.test_company_mc_owner_pilot_detail import build_run,START,INPUTS,HTML,sha,wire
from tools.company_mc_owner_project_current import publish_current,validate_current,FILE
from tools.company_mc_owner_home import render_amc_home
from tools.company_mc_owner_server import read_owner_body

def fixture():
    old,p=build_run()
    r=json.loads(old.receipt_raw)
    policy={"schema":"company.mc.owner-project-pilot-policy/1","prior_run_name":old.name,
        "prior_receipt_pin":sha(old.receipt_raw),"prior_report_pin":sha(old.report_raw),
        "prior_watch_sha256":r["watch_report_sha256"],"prior_watch_scanned_at":r["watch_scanned_at"],
        "expected_inputs":INPUTS}
    return old,p,policy

def save(root,run):
    d=root/run.name;d.mkdir(mode=0o700)
    for n,b in (("receipt.json",run.receipt_raw),("report-input.json",run.report_raw),("report.html",HTML)):
        f=d/n;f.write_bytes(b);f.chmod(0o600)
    return d

class PilotCurrent(unittest.TestCase):
    def test_remove_newest_retains_last_as_dated_unavailable_not_old(self):
        old,p,policy=fixture();raw=wire(p);pin=sha(raw);new,_=build_run(1,True)
        with tempfile.TemporaryDirectory() as x,tempfile.TemporaryDirectory() as y:
            source,dst=Path(x).resolve(),Path(y).resolve();source.chmod(0o700);dst.chmod(0o700)
            save(source,old);d=save(source,new);now=START+timedelta(days=1,minutes=10)
            self.assertEqual(publish_current(dst,source,raw,pin,policy,now),"WRITTEN")
            prior=json.loads((dst/FILE).read_bytes());shown,status=validate_current(prior,raw,pin,policy,now)
            self.assertEqual(status["state"],"OBSERVED");self.assertNotEqual(shown,p)
            d.rename(source/"held-newest")
            self.assertEqual(publish_current(dst,source,raw,pin,policy,now),"WRITTEN")
            value=json.loads((dst/FILE).read_bytes());self.assertEqual(value["state"],"UNAVAILABLE")
            self.assertEqual(value["last_pilot"],prior["last_pilot"])
            preserved,status=validate_current(value,raw,pin,policy,now)
            self.assertEqual(preserved,shown);self.assertEqual(status["state"],"UNAVAILABLE")
            h=render_amc_home(preserved,pilot_status=status,now=now)
            self.assertIn("Свежий локальный отчёт не подтверждён",h);self.assertIn("предыдущие датированные отметки",h)
            self.assertEqual(publish_current(dst,source,raw,pin,policy,now),"UNCHANGED")

    def test_stale_published_sidecar_never_current(self):
        old,p,policy=fixture();raw=wire(p);pin=sha(raw)
        with tempfile.TemporaryDirectory() as x,tempfile.TemporaryDirectory() as y:
            source,dst=Path(x).resolve(),Path(y).resolve();source.chmod(0o700);dst.chmod(0o700)
            save(source,old);now=START+timedelta(minutes=10)
            publish_current(dst,source,raw,pin,policy,now)
            value=json.loads((dst/FILE).read_bytes());shown,status=validate_current(value,raw,pin,policy,now+timedelta(hours=31))
            self.assertEqual(shown,p);self.assertEqual(status["state"],"STALE")
            self.assertEqual(datetime.fromisoformat(status["source_prepared_at"]),datetime.fromisoformat(value["last_pilot"]["source_prepared_at"]))
            self.assertIn("Локальный отчёт устарел",render_amc_home(shown,pilot_status=status,now=now+timedelta(hours=31)))

    def test_missing_sidecar_source_is_explicit_unknown(self):
        old,p,policy=fixture();raw=wire(p);pin=sha(raw);now=START+timedelta(minutes=10)
        with tempfile.TemporaryDirectory() as x,tempfile.TemporaryDirectory() as y:
            source,dst=Path(x).resolve(),Path(y).resolve();source.chmod(0o700);dst.chmod(0o700)
            publish_current(dst,source,raw,pin,policy,now)
            value=json.loads((dst/FILE).read_bytes());shown,status=validate_current(value,raw,pin,policy,now)
            self.assertEqual(shown,p);self.assertEqual(status,{"state":"UNAVAILABLE","source_prepared_at":None})
            self.assertIsNone(value["last_pilot"])

    def test_owner_server_reads_private_dynamic_only_with_pinned_policy(self):
        old,p,policy=fixture();raw=wire(p);pin=sha(raw);new,_=build_run(1,True)
        with tempfile.TemporaryDirectory() as x,tempfile.TemporaryDirectory() as y:
            source,dst=Path(x).resolve(),Path(y).resolve();source.chmod(0o700);dst.chmod(0o700)
            save(source,old);save(source,new);now=START+timedelta(days=1,minutes=10)
            pub=wire(policy)
            for n,b in (("owner-amc-projects.json",raw),("owner-amc-project-pilot-policy.json",pub)):
                f=dst/n;f.write_bytes(b);f.chmod(0o600)
            publish_current(dst,source,raw,pin,policy,now)
            c={"data_directory":str(dst),"project_sha256":pin,"project_pilot_policy_sha256":sha(pub),"awm_child_url":None}
            h=read_owner_body(c,now).decode()
            self.assertIn("Локальные отметки по последнему подтверждённому отчёту",h)
            self.assertNotIn("автоматический запуск",h)
            c["project_pilot_policy_sha256"]="0"*64
            h=read_owner_body(c,now).decode()
            self.assertIn("Свежий локальный отчёт не подтверждён",h)
            self.assertNotIn("Локальные отметки по последнему подтверждённому отчёту",h)

if __name__=="__main__":unittest.main()
