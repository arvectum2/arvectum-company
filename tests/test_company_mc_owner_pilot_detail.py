import copy
import hashlib
import json
import tempfile
from datetime import datetime,timezone,timedelta
from pathlib import Path
import unittest

from tools.company_mc_owner_pilot_detail import PilotDetailRun,select_latest_pilot_run,read_pinned_pilot_run,refresh_local_projection,validate_run,validate_local_projection_envelope
from tools.company_mc_pilot_report import _bytes,_WATCH_FLAGS,_WATCH_SIGNALS
from tools.company_mc_supplied_board_receipts import observe_supplied_board_receipts
from tools.owner_status_watch import git_blob_sha256
from tests.test_company_mc_owner_sources_view import fixture,build,wire,pin

UTC=timezone.utc
START=datetime(2026,12,27,9,tzinfo=UTC)
INPUTS={"inventory":"a"*64,"base_report":"b"*64,"config":"c"*64}
FLAGS={k:False for k in ("complete_company_coverage","actual_acceptance_verified","execution_authorized","historic_base_modified")}
SCOPE="prior_pinned_native_boards_at_observed_public_remote_main"
HTML=b"<!doctype html><title>fixture</title>"
def z(t):return t.isoformat().replace("+00:00","Z")
def sha(b):return hashlib.sha256(b).hexdigest()


def build_run(offset=0,change=False):
    report,owner,sup,public=fixture()
    projection=build(report,owner,sup,public)
    cards=report["projection"]["cards"];ids=[x["project_id"] for x in cards[:3]]
    report["base_brief_sha256"]="d"*64;report["base_inventory_sha256"]=INPUTS["inventory"]
    observation=START+timedelta(days=offset)
    assessed=observation-timedelta(minutes=1);prepared=observation+timedelta(minutes=1)
    scan=observation-timedelta(minutes=2)
    manifest=[];current=[];revisions=[]
    base_text="- [ ] T1"
    base_blob,base_sha=git_blob_sha256(base_text.encode())
    for i,(pid,n) in enumerate(zip(ids,(1,2,38))):
        repo=f"repo{i}"
        head="b"*40 if change and i==0 else "a"*40
        revisions.append(dict(repository=repo,revision_kind="local_tracking_ref",revision_state="local_tracking_ref_observed",
            remote_current_verified=False,local_commit=head,selection_at=z(assessed)))
        for j in range(n):
            identity=dict(project_id=pid,source_scope=SCOPE,repository=repo,path=f"specs/{j}/tasks.md")
            manifest.append(dict(**identity,base_commit="a"*40,blob_oid=base_blob,sha256=base_sha,bytes=len(base_text)))
            text=base_text+"\n- [ ] T2" if change and i==0 else base_text
            blob,digest=git_blob_sha256(text.encode())
            current.append(dict(**identity,current_commit=head,blob_oid=blob,sha256=digest,bytes=len(text),observed_utc=z(observation),board_text=text))
    local=dict(schema="company.mc.local-board-read-review/1",scope="explicit_local_git_objects_only",
         remote_current_verified=False,missing=[],receipt_review=observe_supplied_board_receipts(manifest,current),**FLAGS)
    watchhash=sha(z(scan).encode())
    watch=dict(schema="company.mc.existing-source-watch-summary/1",source_schema="arvectum.company.project-source-watch-report/1",
        scanned_at=z(scan),assessed_at=z(assessed),source_as_of="2026-11-20",
        report_sha256=watchhash,source_sha256="1911e34f4056d7201bae5524c366be698079da581219ff30aa244b87f1e1b126",
        source_blob="c4addaacf3381f789f2798d0b74cd2413a45d60e",coverage=dict(projects=22,source_refs=35,os_exact_paths_delegated=5,
        review_signals={k:22 if i==0 else 0 for i,k in enumerate(_WATCH_SIGNALS)}),**{k:False for k in _WATCH_FLAGS})
    report["source_watch_summary"]=watch
    report["local_board_review"]=dict(schema="company.mc.local-board-review-input/1",base_inventory_sha256=report["base_inventory_sha256"],
        base_brief_sha256=report["base_brief_sha256"],receipt_report_sha256=sha(_bytes(local)),prior_boards=manifest,report=local,
        pilot_provenance=dict(pilot_project_labels=sorted(x["label"] for x in cards[:3]),fresh_local_report_sha256=sha(_bytes(local)),
              previous_local_report_sha256=None,watch_report_sha256=watchhash,retained_nonpilot_paths=0))
    raw=_bytes(report);name="amc-pilot-"+prepared.strftime("%Y%m%dT%H%M%S%fZ")
    receipt=dict(schema="company.mc.pilot-run-receipt/1",status="complete",run_name=name,assessed_at=z(assessed),
        prepared_at=z(prepared),watch_report_sha256=watchhash,watch_scanned_at=z(scan),
        input_sha256=INPUTS,local_revision_observations=revisions,outputs={"report-input.json":{"sha256":sha(raw),"bytes":len(raw)},
          "report.html":{"sha256":sha(HTML),"bytes":len(HTML)}},remote_current_verified=False,execution_authorized=False,actual_acceptance_verified=False)
    return PilotDetailRun(name,_bytes(receipt),raw,sha(HTML),len(HTML)),projection


def repack(run,mutate=None,receipt_mutate=None):
    d=json.loads(run.report_raw);r=json.loads(run.receipt_raw)
    if mutate:mutate(d)
    raw=_bytes(d);r["outputs"]["report-input.json"]={"sha256":sha(raw),"bytes":len(raw)}
    if receipt_mutate:receipt_mutate(r)
    return PilotDetailRun(run.name,_bytes(r),raw,run.html_sha256,run.html_bytes)


def refresh(p,prior,current,when=None,prior_pin=None):
    return refresh_local_projection(projection_raw=wire(p),projection_pin=pin(wire(p)),prior_run=prior,
        prior_receipt_pin=prior_pin or sha(prior.receipt_raw),latest_run=current,expected_inputs=INPUTS,
        now=when or START+timedelta(days=1,minutes=10))


class PilotDetail(unittest.TestCase):
    def test_update_only_local_metrics_and_preserve_other_layers(self):
        prior,p=build_run();new,_=build_run(1,True)
        result=refresh(p,prior,new)
        self.assertEqual(result["state"],"REFRESHED_LOCAL_METRICS")
        self.assertEqual(result["scope"],{"projects":3,"boards":41})
        self.assertEqual(result["primary_promotions"],0)
        for old,after in zip(p["rows"],result["projection"]["rows"]):
            self.assertEqual({k:v for k,v in old.items() if k!="local_pilot"},{k:v for k,v in after.items() if k!="local_pilot"})
        row=next(r for r in result["projection"]["rows"] if r["label"]=="Fixture 0")
        self.assertEqual(row["local_pilot"]["open"],2)
        self.assertEqual(row["local_pilot"]["at"],(START+timedelta(days=1)).isoformat())

    def test_replay_does_not_retime_and_prior_pin_required(self):
        prior,p=build_run()
        self.assertEqual(refresh(p,prior,prior)["projection"],p)
        with self.assertRaises(ValueError):refresh(p,prior,prior,prior_pin="0"*64)

    def test_forged_nonpilot_and_prior_output_rejected(self):
        old,p=build_run();new,_=build_run(1)
        for bad in (repack(new,lambda d:d["projection"]["cards"][0].update(label="invented")),
                    repack(new,receipt_mutate=lambda r:r.update(actual_acceptance_verified=True)),
                    repack(new,lambda d:d["local_board_review"].update(receipt_report_sha256="f"*64)),
                    repack(new,receipt_mutate=lambda r:r["input_sha256"].update(config="0"*64))):
            with self.assertRaises(ValueError):refresh(p,old,bad)

    def test_read_side_envelope_cannot_modify_other_layers(self):
        prior,p=build_run();new,_=build_run(1,True);result=refresh(p,prior,new)
        args=dict(baseline_projection_raw=wire(p),baseline_pin=pin(wire(p)),
            prior_receipt_pin=sha(prior.receipt_raw),prior_report_pin=sha(prior.report_raw),
            prior_watch_sha256=json.loads(prior.receipt_raw)["watch_report_sha256"],
            prior_watch_scanned_at=json.loads(prior.receipt_raw)["watch_scanned_at"],now=START+timedelta(days=1,minutes=10))
        self.assertEqual(validate_local_projection_envelope(result,**args),result["projection"])
        for mutate in (lambda d:d.update(primary_promotions=1),
             lambda d:d["projection"]["rows"][0].update(context="HELD_ARCHIVE_NOT_CURRENT_PUBLIC_MAIN"),
             lambda d:d["projection"]["rows"][0]["primary"].update(open=999),
             lambda d:d["projection"]["rows"][0]["supplements"][0].update(at="2026-12-28T09:00:00Z"),
             lambda d:next(r for r in d["projection"]["rows"] if r["label"]=="Fixture 0")["local_pilot"].update(boards=2),
             lambda d:d.update(source_run_name="amc-pilot-20261227T090100000000Z"),
             lambda d:d.update(baseline_pilot_receipt_sha256="0"*64),
             lambda d:d.update(state="UNCHANGED_LOCAL_METRICS")):
            q=copy.deepcopy(result);mutate(q)
            with self.assertRaises(ValueError):validate_local_projection_envelope(q,**args)
        args["now"]+=timedelta(hours=31)
        with self.assertRaises(ValueError):validate_local_projection_envelope(result,**args)

    def test_watch_scan_clock_and_hash_cannot_regress_or_rewrite(self):
        prior,p=build_run();new,_=build_run(1)
        r=json.loads(prior.receipt_raw);before=r["watch_scanned_at"];pin=r["watch_report_sha256"]
        for at,h in ((z(datetime.fromisoformat(before)-timedelta(minutes=1)),pin),
                     (before,"f"*64),(z(datetime.fromisoformat(before)+timedelta(minutes=1)),pin)):
            def change(report):
                report["source_watch_summary"].update(scanned_at=at,report_sha256=h)
                report["local_board_review"]["pilot_provenance"]["watch_report_sha256"]=h
            bad=repack(new,change,lambda receipt:receipt.update(watch_scanned_at=at,watch_report_sha256=h))
            with self.assertRaises(ValueError):refresh(p,prior,bad)

    def test_prior_history_allowed_but_latest_stale_rejected(self):
        prior,p=build_run();new,_=build_run(3,True)
        self.assertEqual(refresh(p,prior,new,when=START+timedelta(days=3,minutes=10))["state"],"REFRESHED_LOCAL_METRICS")
        with self.assertRaises(ValueError):refresh(p,prior,prior,when=START+timedelta(days=2))

    def test_latest_invalid_group_does_not_fall_back(self):
        prior,p=build_run()
        with tempfile.TemporaryDirectory() as name:
            root=Path(name).resolve();root.chmod(0o700)
            d=root/prior.name;d.mkdir(mode=0o700)
            for n,b in (("receipt.json",prior.receipt_raw),("report-input.json",prior.report_raw),("report.html",HTML)):
                f=d/n;f.write_bytes(b);f.chmod(0o600)
            self.assertEqual(select_latest_pilot_run(root,INPUTS,START+timedelta(minutes=10)),prior)
            new,_=build_run(1);(root/new.name).mkdir(mode=0o700)
            with self.assertRaises((ValueError,OSError)):select_latest_pilot_run(root,INPUTS,START+timedelta(days=1,minutes=10))
            self.assertEqual(read_pinned_pilot_run(root,prior.name,sha(prior.receipt_raw),INPUTS,START+timedelta(days=3)),prior)
            with self.assertRaises(ValueError):read_pinned_pilot_run(root,prior.name,"0"*64,INPUTS,START+timedelta(days=3))

if __name__=="__main__":unittest.main()
