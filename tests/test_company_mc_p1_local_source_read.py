import hashlib
from datetime import datetime,timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from tools import company_mc_p1_local_source_read as m

PIN="1"*40
OTHER="2"*40
NOW=datetime(2026,12,27,15,tzinfo=timezone.utc)
BOARD="specs/001-a/tasks.md"
RAW=b"# Tasks\n- [ ] T001 one\n- [x] T002 two\n"
OID=hashlib.sha1(b"blob "+str(len(RAW)).encode()+b"\0"+RAW).hexdigest()


class Git:
    def __init__(self,rev=PIN,finish=PIN,blob=(OID,RAW)):
        self.revs=iter((rev,finish));self.value=blob;self.read=[]
    def revision(self,ref):return next(self.revs)
    def blob(self,rev,path):self.read.append((rev,path));return self.value


def lane():
    return {"observed_remote_identity":{"head":OTHER,"observed_at_utc":"2026-12-27T12:00:00Z"}}


def group(ref="refs/heads/main"):
    return {"observed_revision":PIN,"ref":ref,"location":"unused","paths":[BOARD]}


class P1ReadTest(unittest.TestCase):
    def test_actual_local_markers_not_acceptance(self):
        g=Git();r=m._observe_group(lane(),group(),lambda _:g)
        self.assertEqual(r["state"],"OBSERVED")
        self.assertEqual(r["dated_remote_comparison"]["state"],"LOCAL_DIFFERS_FROM_DATED_REMOTE_PIN")
        self.assertEqual(r["sources"][0]["task_counts"],{"open":1,"checked_unverified":1})
        self.assertFalse(r["sources"][0]["actual_acceptance_verified"]);self.assertFalse(r["remote_current_verified"])
    def test_isolated_HEAD_uses_original_pinned_not_current_head(self):
        g=Git(OTHER,OTHER);r=m._observe_group(lane(),group("HEAD"),lambda _:g)
        self.assertEqual(g.read,[(PIN,BOARD)]);self.assertEqual(r["observed_revision"],PIN)
        self.assertEqual(r["checked_ref_revision"],OTHER);self.assertEqual(r["basis"],"ISOLATED_PINNED_REVIEW")
    def test_named_ref_move_does_not_confirm(self):
        r=m._observe_group(lane(),group(),lambda _:Git(PIN,OTHER))
        self.assertEqual(r["state"],"REF_MOVED_DURING_READ");self.assertEqual(r["sources"][0]["state"],"UNAVAILABLE")
    def test_missing_and_bad_blob_not_observed(self):
        for value in (None,("3"*40,RAW)):
            r=m._observe_group(lane(),group(),lambda _:Git(blob=value))
            self.assertNotEqual(r["state"],"OBSERVED");self.assertEqual(r["sources"][0]["state"],"UNAVAILABLE")
    def test_tracking_branch_not_current_remote(self):
        r=m._observe_group(lane(),group("refs/remotes/origin/brand/identity-v3"),lambda _:Git(OTHER,OTHER))
        self.assertEqual(r["basis"],"CACHED_REMOTE_TRACKING_BRANCH");self.assertFalse(r["remote_current_verified"])
        self.assertEqual(r["dated_remote_comparison"]["state"],"LOCAL_AT_DATED_REMOTE_PIN")
    def test_policy_tampered_or_unknown_path(self):
        with self.assertRaises(ValueError):m.load_policy(b'{}',NOW)
        self.assertFalse(m._rel("../outside"));self.assertFalse(m._rel("/outside"))
    def test_report_append_only_private(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();root.chmod(0o700)
            report={"schema":m.REPORT_SCHEMA,"policy_sha256":m.POLICY_SHA256,"provider_calls":0,"observed_at_utc":NOW.isoformat()}
            f=m.publish_report(report,root);self.assertEqual(f.stat().st_mode&0o777,0o600)
            with self.assertRaises(FileExistsError):m.publish_report(report,root)
            root.chmod(0o755)
            with self.assertRaises(ValueError):m.publish_report(report,root)
