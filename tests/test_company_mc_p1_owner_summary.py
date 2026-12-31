import copy
from datetime import timedelta
import unittest
from unittest.mock import patch
from tools import company_mc_p1_owner_summary as m
from tools.company_mc_p1_local_source_read import read_p1_observation,wire
from tests.test_company_mc_p1_local_source_read import NOW,PIN,Git

def fixture():
    lanes=[]
    for i,(label,n) in enumerate(m.EXPECTED.items()):
        lanes.append({"label":label,"route":m.ROUTES[label],"unique_task_board_paths":n,
            "observed_remote_identity":{},"native_groups":[{"ref":"refs/heads/main","observed_revision":PIN,"location":"unused","paths":[f"specs/{i}-{j}/tasks.md" for j in range(n)]}]})
    p={"lanes":lanes,"held_calculator":{"state":"HELD_REFERENCE_ONLY","no_current_daily_feed":True},"awm":{"state":"SEPARATE_EXISTING_CONTOUR","duplicate_collector":False}}
    with patch("tools.company_mc_p1_local_source_read.load_policy",return_value=p):
        r=read_p1_observation(b"",NOW,lambda _:Git())
    return p,r

class P1SummaryTests(unittest.TestCase):
    def projector(self,p,r,now=NOW):
        raw=wire(r)
        with patch.object(m,"load_policy",return_value=p):return m.project_p1_report(raw,m.sha(raw),b"",now)
    def test_metadata_dated_no_raw_paths(self):
        p,r=fixture();v=self.projector(p,r)
        self.assertEqual(v["observed_unique_task_boards"],49)
        self.assertNotIn(b"specs/",wire(v));self.assertNotIn(PIN.encode(),wire(v))
        self.assertFalse(v["remote_current_verified"]);self.assertFalse(v["actual_acceptance_verified"])
        old=self.projector(p,r,NOW+timedelta(hours=31));self.assertEqual(old["state"],"HISTORICAL");self.assertEqual(old["source_observed_at_utc"],v["source_observed_at_utc"])
    def test_path_substitution_and_invented_counts_rejected(self):
        p,r=fixture()
        for kind in ('path','count','scope','duplicate','flag'):
            v=copy.deepcopy(r);g=v["lanes"][0]["groups"][0]
            if kind=='path':g["sources"][0]["path"]="specs/different/tasks.md"
            elif kind=='count':v["observed_unique_task_boards"]=50
            elif kind=='scope':g["basis"]="CACHED_REMOTE_TRACKING_BRANCH"
            elif kind=='duplicate':g["sources"][0]["duplicate_task_ids"]=1
            else:v["actual_acceptance_verified"]=True
            with self.assertRaises(ValueError):self.projector(p,v)
    def test_future_and_wrong_pin_rejected(self):
        p,r=fixture();self.assertRaises(ValueError,self.projector,p,r,NOW-timedelta(seconds=1))
        with patch.object(m,"load_policy",return_value=p):
            with self.assertRaises(ValueError):m.project_p1_report(wire(r),"0"*64,b"",NOW)

class P1LatestTests(unittest.TestCase):
    def test_missing_corrupt_newest_and_deleted_newest_not_current(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        import os
        from tools.company_mc_p1_local_source_read import publish_report
        p,r=fixture()
        with TemporaryDirectory() as d,patch.object(m,"load_policy",return_value=p):
            root=Path(d).resolve();root.chmod(0o700)
            self.assertEqual(m.select_latest_summary(root,b"",NOW)["state"],"UNAVAILABLE")
            old=publish_report(r,root);first=m.select_latest_summary(root,b"",NOW)
            self.assertEqual(first["state"],"DATED_LOCAL_OBSERVATION")
            later=NOW+timedelta(minutes=1);updated=copy.deepcopy(r);updated["observed_at_utc"]=later.isoformat()
            new=publish_report(updated,root);second=m.select_latest_summary(root,b"",later,first["last_confirmed"])
            self.assertEqual(second["state"],"DATED_LOCAL_OBSERVATION")
            new.unlink()
            lost=m.select_latest_summary(root,b"",later,second["last_confirmed"])
            self.assertEqual(lost,{"state":"UNAVAILABLE","last_confirmed":second["last_confirmed"],"summary":None})
            new.write_bytes(b"{bad");new.chmod(0o600)
            self.assertEqual(m.select_latest_summary(root,b"",later,second["last_confirmed"]),lost)
