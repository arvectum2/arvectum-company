"""Synthetic shadow pointer contract; no source dispatch or actual pointer read."""
from datetime import timedelta
from pathlib import Path
import json,tempfile,unittest
from tools.company_mc_dtr_shadow_pointer import SCOPE,read_shadow_export,select_display
from tools.company_mc_owner_tenders_view import render_tender_sections
from tools.company_mc_owner_tender_snapshot import write_tender_inputs
from tests.test_company_mc_dtr_active_shortlist import wire,OBS,T,sha,canonical


def put(p,b):
    p.write_bytes(b);p.chmod(0o600)

def make(home,due=False):
    home.chmod(0o700);obs=OBS+timedelta(days=int(due));report,rows=wire(at=obs,missing223=False)
    report["cells"]+=[{"slice":"PRIZ-2026-12-26-77","status":"VERIFIED"},{"slice":"RI223-2026-12-26-77","status":"VERIFIED"}]
    cells=[{'slice':kind+'-2026-12-27-'+region+suffix,'status':'VERIFIED' if due else 'NOT_DUE'}
      for region in ('77','78') for kind,suffix in (('PRIZ',''),('PRIZ','-epNotificationEZK2020'),('PRIZ','-epNotificationEOK2020'),('RI223',''))]
    if due:report["cells"]+=cells
    for p,law in (("arvectum-it","PRIZ"),("arvectum-it-223","RI223")):
        matching=[c for c in report["cells"] if c["slice"].startswith(law+"-")]
        report["profile_coverage"]["profiles"][p].update(planned_cells=len(matching),verified_cells=len(matching),scope_sha256=sha(canonical(matching)))
    tick=obs-timedelta(seconds=10);pub=obs+timedelta(seconds=1)
    entry='tick-'+tick.isoformat(timespec='microseconds').replace(':','')
    reports=home/'reports';reports.mkdir(mode=0o700)
    out=reports/('report-'+entry);out.mkdir(mode=0o700)
    put(out/'REPORT.json',canonical(report));put(out/'active-shortlist.jsonl',rows)
    journal=home/'journal';journal.mkdir(mode=0o700);j=journal/entry;j.mkdir(mode=0o700)
    plan='a'*64;intent=canonical({'plan_sha256':plan,'at_utc':tick.isoformat()});put(j/'intent.json',intent)
    p={'schema':'tender.dtr-soap-owner-latest/1','tick_intent_sha256':sha(intent),'tick_at_utc':tick.isoformat(),'publication_utc':pub.isoformat(),
       'observed_at_utc':obs.isoformat(),'scope':SCOPE,'started_cells_not_exact_post_counts':{},'status':'NO_WORK',
       'closed_through':'2026-12-27' if due else '2026-12-26','plan_sha256':plan,'plan_roll':None,
       'coverage':{'states':{'VERIFIED' if due else 'NOT_DUE':8},'verified_archives':0,'pending_archives':0,'documents':0,'review_cells':0,
          'rate_limit_until_utc':None,'oldest_incomplete':None,'cells':cells},
       'governor_cap':0,'daily_tick_used_utc':1,'daily_tick_cap':48,'per_cell_archive_cap':16,'report_dir':str(out),
       'report_sha256':sha(canonical(report)),'active_shortlist_sha256':sha(rows),'current_market_complete':False}
    put(j/'result.json',canonical(p));put(home/'latest.json',canonical(p))
    return p,out,j

class ShadowPointer(unittest.TestCase):
    def test_exact_report_history_is_not_new_day_intake(self):
        with tempfile.TemporaryDirectory() as x:
            root=Path(x).resolve();p,_,_=make(root)
            result=read_shadow_export(root,T)
            self.assertEqual(len(result["projection"]["rows"]),1)
            self.assertEqual(result["latest"]["current_plan_cell_states"],{"NOT_DUE":8})
            self.assertEqual(result["latest"]["closed_through"],"2026-12-26")
            self.assertFalse(result["latest"]["current_market_complete"])
            self.assertEqual(result["attempt"]["read_state"],"UNAVAILABLE")
            put(root/'attempt-status.json',canonical({'schema':'tender.dtr-soap-shadow-attempt/1','status':'NO_WORK','observed_at_utc':T.isoformat(),'current_market_complete':False}))
            self.assertEqual(read_shadow_export(root,T)["attempt"]["relation"],"AT_OR_AFTER_PUBLICATION")

    def test_path_escape_future_publication_wrong_scope_and_journal_mismatch(self):
        for mutation in (lambda p:p.update(report_dir='/tmp'),
            lambda p:p.update(publication_utc=(T+timedelta(seconds=1)).isoformat()),
            lambda p:p.update(current_market_complete=True),lambda p:p.update(tick_intent_sha256='b'*64),
            lambda p:p.update(closed_through='2026-12-29'),lambda p:p["coverage"].update(states={"NOT_DUE":7})):
            with tempfile.TemporaryDirectory() as x:
                root=Path(x).resolve();p,out,j=make(root);mutation(p)
                put(root/'latest.json',canonical(p));put(j/'result.json',canonical(p))
                with self.assertRaises((ValueError,OSError)):read_shadow_export(root,T)
        with tempfile.TemporaryDirectory() as x:
            root=Path(x).resolve();p,out,j=make(root)
            put(j/'result.json',b'{}')
            with self.assertRaises(ValueError):read_shadow_export(root,T)
    def test_display_preserves_archive_on_missing_latest_and_attempt(self):
        with tempfile.TemporaryDirectory() as x,tempfile.TemporaryDirectory() as y:
            root=Path(x).resolve();p,out,j=make(root);dst=Path(y).resolve();dst.chmod(0o700)
            archive,status=select_display(root,None,None,T)
            self.assertEqual(status["state"],"OBSERVED")
            body=render_tender_sections(dtr_active_export=archive,dtr_shadow_status=status,now=T)
            self.assertIn("Synthetic service",body);self.assertIn("Новые даты пилота ещё не закрыты",body)
            self.assertNotIn("Новые даты пилота",body.split("<details class=\"amc-tender-diagnostics\">")[0])
            self.assertEqual(write_tender_inputs(dst,{"dtr_active_export":archive,"dtr_shadow_status":status},T),"WRITTEN")
            (root/"latest.json").unlink()
            put(root/"attempt-status.json",canonical({"schema":"tender.dtr-soap-shadow-attempt/1","status":"HOLD_INPUT_OR_EVIDENCE","observed_at_utc":T.isoformat(),"current_market_complete":False}))
            previous,unavailable=select_display(root,archive,status,T+timedelta(seconds=1))
            self.assertEqual(previous,archive);self.assertEqual(unavailable["state"],"UNAVAILABLE")
            self.assertEqual(unavailable["last_publication_utc"],status["last_publication_utc"])
            self.assertEqual(unavailable["attempt"]["status"],"HOLD_INPUT_OR_EVIDENCE")
            body=render_tender_sections(dtr_active_export=previous,dtr_shadow_status=unavailable,now=T+timedelta(seconds=1))
            self.assertIn("Последняя подтверждённая подборка DTR; новая выгрузка не подтверждена",body)
            self.assertIn("Synthetic service",body);self.assertIn("входные данные требуют проверки",body)
            self.assertEqual(write_tender_inputs(dst,{"dtr_active_export":archive,"dtr_shadow_status":unavailable},T+timedelta(seconds=1)),"WRITTEN")
    def test_partial_current_plan_oldest_incomplete_suffix(self):
        with tempfile.TemporaryDirectory() as x:
            root=Path(x).resolve();p,_,j=make(root)
            c=p["coverage"];c["cells"][1]["status"]="REVIEW";c["states"]={"NOT_DUE":7,"REVIEW":1}
            c["oldest_incomplete"]=c["cells"][1]["slice"].split("-",1)[1]
            put(root/"latest.json",canonical(p));put(j/"result.json",canonical(p))
            self.assertEqual(read_shadow_export(root,T)["latest"]["current_plan_cell_states"]["REVIEW"],1)
    def test_future_verified_invented_and_closed_status_conflict(self):
        with tempfile.TemporaryDirectory() as x:
            root=Path(x).resolve();p,_,j=make(root)
            for c in p["coverage"]["cells"]:c["status"]="VERIFIED"
            p["coverage"]["states"]={"VERIFIED":8}
            put(root/"latest.json",canonical(p));put(j/"result.json",canonical(p))
            with self.assertRaises(ValueError):read_shadow_export(root,T)
        with tempfile.TemporaryDirectory() as x:
            root=Path(x).resolve();p,_,j=make(root,due=True);when=T+timedelta(days=1)
            self.assertEqual(read_shadow_export(root,when)["latest"]["current_plan_cell_states"],{"VERIFIED":8})
            c=p["coverage"];c["cells"][0]["status"]="REVIEW";c["states"]={"VERIFIED":7,"REVIEW":1}
            c["oldest_incomplete"]=c["cells"][0]["slice"].split("-",1)[1]
            put(root/"latest.json",canonical(p));put(j/"result.json",canonical(p))
            with self.assertRaises(ValueError):read_shadow_export(root,when)

    def test_attempt_same_clock_rewrite_across_unavailable_gap_rejected(self):
        with tempfile.TemporaryDirectory() as x,tempfile.TemporaryDirectory() as y:
            root=Path(x).resolve();p,_,_=make(root);dst=Path(y).resolve();dst.chmod(0o700)
            a={"schema":"tender.dtr-soap-shadow-attempt/1","status":"HOLD_INPUT_OR_EVIDENCE","observed_at_utc":T.isoformat(),"current_market_complete":False}
            put(root/"attempt-status.json",canonical(a))
            archive,status=select_display(root,None,None,T)
            write_tender_inputs(dst,{"dtr_active_export":archive,"dtr_shadow_status":status},T)
            (root/"attempt-status.json").unlink()
            _,missing=select_display(root,archive,status,T+timedelta(seconds=1))
            self.assertEqual(missing["last_attempt_status"],"HOLD_INPUT_OR_EVIDENCE")
            write_tender_inputs(dst,{"dtr_active_export":archive,"dtr_shadow_status":missing},T+timedelta(seconds=1))
            a["status"]="PASS";put(root/"attempt-status.json",canonical(a))
            _,replay=select_display(root,archive,missing,T+timedelta(seconds=2))
            self.assertEqual(replay["attempt"]["read_state"],"UNAVAILABLE")
            self.assertEqual(replay["last_attempt_status"],"HOLD_INPUT_OR_EVIDENCE")
            bad=dict(replay,last_attempt_status="PASS")
            with self.assertRaises(ValueError):write_tender_inputs(dst,{"dtr_active_export":archive,"dtr_shadow_status":bad},T+timedelta(seconds=2))
            with self.assertRaises(ValueError):write_tender_inputs(dst,{"dtr_active_export":archive},T+timedelta(seconds=2))
    def test_typed_sidecar_cannot_claim_future_verified_or_false_attempt_relation(self):
        from copy import deepcopy
        with tempfile.TemporaryDirectory() as x,tempfile.TemporaryDirectory() as y:
            root=Path(x).resolve();p,_,_=make(root);dst=Path(y).resolve();dst.chmod(0o700)
            a={"schema":"tender.dtr-soap-shadow-attempt/1","status":"PASS","observed_at_utc":T.isoformat(),"current_market_complete":False}
            put(root/"attempt-status.json",canonical(a));archive,status=select_display(root,None,None,T)
            bad=deepcopy(status);bad["latest"]["current_plan_cell_states"]={"VERIFIED":8}
            with self.assertRaises(ValueError):write_tender_inputs(dst,{"dtr_active_export":archive,"dtr_shadow_status":bad},T)
            body=render_tender_sections(dtr_active_export=archive,dtr_shadow_status=bad,now=T)
            self.assertNotIn("Проверенные ячейки плана: 8",body);self.assertIn("Публикация нового источника не подтверждена",body)
            bad=deepcopy(status);bad["attempt"]["relation"]="BEFORE_PUBLICATION"
            with self.assertRaises(ValueError):write_tender_inputs(dst,{"dtr_active_export":archive,"dtr_shadow_status":bad},T)
    def test_omitted_fixed_history_cannot_replace_previous_source(self):
        with tempfile.TemporaryDirectory() as x:
            root=Path(x).resolve();p,out,j=make(root)
            report,rows=wire(missing223=False) # Valid smaller source, but missing two admitted historical cells.
            put(out/"REPORT.json",canonical(report));p["report_sha256"]=sha(canonical(report))
            put(j/"result.json",canonical(p));put(root/"latest.json",canonical(p))
            with self.assertRaises(ValueError):read_shadow_export(root,T)
    def test_tampered_shortlist_and_missing_attempt(self):
        with tempfile.TemporaryDirectory() as x:
            root=Path(x).resolve();p,out,j=make(root)
            put(root/'attempt-status.json',canonical({'schema':'wrong','status':'PASS'}))
            self.assertEqual(read_shadow_export(root,T)["attempt"]["read_state"],"UNAVAILABLE")
            put(out/'active-shortlist.jsonl',b'')
            with self.assertRaises(ValueError):read_shadow_export(root,T)

if __name__=="__main__":unittest.main()
