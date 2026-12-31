import copy,json,tempfile,unittest
from pathlib import Path
from datetime import timedelta
from unittest.mock import patch
from tests.test_company_mc_p1_owner_summary import fixture,NOW
from tools import company_mc_p1_owner_summary as upstream
from tools.company_mc_p1_local_source_read import publish_report,POLICY_SHA256
from tools.company_mc_owner_p1_view import VIEW_POLICY,FILENAME,publish_summary,render_summary,read_verified_display,validate_policy,validate_display

class OwnerP1View(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        root=Path(self.tmp.name).resolve();self.data=root/"data";self.reports=root/"p1-reports"
        for d in (self.data,self.reports):d.mkdir(mode=0o700)
        self.policy={"schema":VIEW_POLICY,"source_policy_sha256":POLICY_SHA256,"report_directory":str(self.reports)}
        self.fixture,self.r=fixture()
        patcher=patch.object(upstream,"load_policy",return_value=self.fixture);patcher.start();self.addCleanup(patcher.stop)
    def view(self):return json.loads((self.data/FILENAME).read_bytes())
    def publish(self,now=NOW):return publish_summary(self.data,self.policy,b"",now)
    def test_no_rehearsal_no_report_and_real_shape_dated_only(self):
        self.assertEqual(self.publish(),"WRITTEN");self.assertIn("Ожидается первый штатный",render_summary(self.view(),NOW))
        with self.assertRaises(ValueError):validate_policy(dict(self.policy,report_directory=str(self.reports.parent/"private-rehearsal"/"p1-reports")))
        publish_report(self.r,self.reports);self.assertEqual(self.publish(),"WRITTEN")
        v=self.view();h=render_summary(v,NOW);self.assertIn("Проверено 49 из 49 досок 7 проектов.",h)
        self.assertIn("не проверка актуального удалённого main",h);self.assertIn("не подтверждают готовность или приёмку",h)
        self.assertEqual(self.publish(),"UNCHANGED")
    def test_watermark_newest_mismatch_and_deleted_latest(self):
        publish_report(self.r,self.reports);self.publish();old=self.view()
        later=NOW+timedelta(minutes=1);new=copy.deepcopy(self.r);new["observed_at_utc"]=later.isoformat();leaf=publish_report(new,self.reports)
        # A newly published report awaits the next existing metadata tick.
        self.assertEqual(read_verified_display(old,self.policy,b"",later)["state"],"UNAVAILABLE")
        self.publish(later);v=self.view();self.assertEqual(read_verified_display(v,self.policy,b"",later),v)
        leaf.unlink();self.publish(later);bad=self.view()
        self.assertEqual(bad["state"],"UNAVAILABLE");self.assertIsNone(bad["summary"]);self.assertEqual(bad["last_confirmed"],v["last_confirmed"])
        h=render_summary(bad,later);self.assertIn("последняя дата:",h);self.assertNotIn("Проверено 49 из 49",h)
    def test_read_side_rejects_forged_counts_and_ready_flag(self):
        publish_report(self.r,self.reports);self.publish();v=self.view()
        bad=copy.deepcopy(v);bad["summary"]["rows"][0]["groups"][0]["literal_marker_counts"]["open"]=999
        validate_display(bad,NOW) # shape alone insufficient
        self.assertEqual(read_verified_display(bad,self.policy,b"",NOW)["state"],"UNAVAILABLE")
        bad=copy.deepcopy(v);bad["summary"]["remote_current_verified"]=True
        with self.assertRaises(ValueError):validate_display(bad,NOW)
    def test_historical_keeps_true_source_clock(self):
        publish_report(self.r,self.reports);self.publish();old=self.view();later=NOW+timedelta(hours=31)
        v=read_verified_display(old,self.policy,b"",later)
        self.assertEqual(v["state"],"HISTORICAL");self.assertEqual(v["last_confirmed"],old["last_confirmed"])
        self.assertIn("историческое локальное наблюдение",render_summary(v,later))

if __name__=="__main__":unittest.main()
