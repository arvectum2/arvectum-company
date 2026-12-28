"""Synthetic evidence only: no real receipt, procurement or production data."""
import copy,hashlib,json,unittest,tempfile
from pathlib import Path
from datetime import datetime,timedelta,timezone
from tools.company_mc_owner_geh_shortlist import project_geh_shortlist,validate_geh_shortlist
from tools.company_mc_owner_tenders_view import render_tender_sections,_combined
from tools.company_mc_owner_tender_snapshot import _progress,write_tender_inputs
from tools.company_mc_owner_geh_reader import read_immutable_run,read_admitted_geh
T=datetime(2026,1,2,12,tzinfo=timezone.utc)
def stamp(dt):return dt.isoformat()
def dump(v):return json.dumps(v).encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def fixture():
    def row(kind,rid):
        return {"source":"GEH","external_id":kind+":"+str(rid),"title":"<synthetic>",
          "buyer_as_published":"Example buyer","organizer_as_published":"Example organizer",
          "price_as_published":"1 000 ₽","procurement_number_as_published":"N-1",
          "deadline_utc":stamp(T+timedelta(days=4)),"observed_at_utc":stamp(T-timedelta(hours=6)),
          "first_party_source_url":f"https://etpgpb.ru/procedures/{kind}/{rid}-example/","source_sha256":"1"*64,
          "evidence_status":"PUBLIC_LIST_CARD_RECHECK" if kind=="etp" else "MARKET_RESEARCH_ONLY"}
    rows=[row("etp",100),row("price_request",101)]
    summary={"pages":2,"captured":8,"accepted":5,"review":3,"actually_inserted":3,
     "matching_unexpired":2,"new_relevant":1,"already_known_relevant":1,
     "capture_status":"verified_hash_and_recovered_database_replay","original_attempt_status":"blocked",
     "recovery_state_sha256":"2"*64,"recovery_plan_sha256":"3"*64,"recovery_completed_at_utc":stamp(T-timedelta(hours=1))}
    report={"schema":"arvectum_commercial_watch_v1","scope":"read_only_first_party_observations_not_live_eligibility",
            "production_database_modified":False,"submissions_sent":False,"generated_for_utc":stamp(T),
            "geh":{"summary":summary,"candidates":rows},"sibur":{"untrusted":"unrelated"}}
    receipt={"status":"completed","production_database_modified":False,"external_submissions_sent":False,
      "run_id":"20260102T120000000000Z","completed_at":stamp(T),"geh_relevant":2,
      "source_sha256":{"original_guarded_state.json":"4"*64,"recovery_state.json":"2"*64,"recovery_plan_sha256":"3"*64,
         **{k:"6"*64 for k in ("gpb-geh-section-receipts.json","verified-active-plan.json","receipts.json","normalized.json")},"state.json":"2"*64},
      "shortlist_signature":{"geh:"+r["external_id"]:{k:r[k] for k in ("deadline_utc","title","price_as_published")} for r in rows}}
    return receipt,report
def project(r,p):
    r=copy.deepcopy(r);b=dump(p);r["report_json_sha256"]=sha(b);a=dump(r)
    return project_geh_shortlist(a,b,sha(a),T)
class GehTests(unittest.TestCase):
    def test_projection_and_render(self):
        v=project(*fixture());self.assertEqual(len(v["rows"]),2);self.assertFalse(v["eligibility_verified"])
        h=render_tender_sections(geh_shortlist=v,now=T)
        self.assertEqual(h.count("Карточка ЭТП ГПБ"),2);self.assertIn("Запросы цен · отдельно",h)
        self.assertIn("&lt;synthetic&gt;",h);self.assertNotIn("<synthetic>",h)
        self.assertIn("нового сбора это не означает",h);self.assertIn("СИБУР — отдельная",h)
        self.assertIn("2 тематических совпадений",h);self.assertIn("1 карточек и 1 запросов цен",h)
    def test_receipt_digest_and_body(self):
        r,p=fixture();b=dump(p);r["report_json_sha256"]=sha(b);a=dump(r)
        for pin,body in (("0"*64,b),(sha(a),b+b" ")):
            with self.assertRaises(ValueError):project_geh_shortlist(a,body,pin,T)
    def test_reject_wrong_source_id_and_flags(self):
        for key,bad in (("first_party_source_url","https://etpgpb.ru/procedures/etp/999/"),
                        ("first_party_source_url","https://etpgpb.ru.evil/procedures/etp/100/"),
                        ("first_party_source_url","https://etpgpb.ru/procedures/etp/100/?x=1"),
                        ("evidence_status","MARKET_RESEARCH_ONLY"),("source","SIBUR")):
            r,p=fixture();p["geh"]["candidates"][0][key]=bad
            with self.assertRaises(ValueError):project(r,p)
        r,p=fixture();p["production_database_modified"]=True
        with self.assertRaises(ValueError):project(r,p)
    def test_recovery_and_signature(self):
        r,p=fixture();r["source_sha256"]["recovery_state.json"]="9"*64
        with self.assertRaises(ValueError):project(r,p)
        r,p=fixture();r["shortlist_signature"]["geh:etp:100"]["title"]="forged"
        with self.assertRaises(ValueError):project(r,p)
        r,p=fixture();p["geh"]["candidates"].append(copy.deepcopy(p["geh"]["candidates"][0]))
        with self.assertRaises(ValueError):project(r,p)
    def test_stale_and_missing(self):
        v=project(*fixture());h=render_tender_sections(geh_shortlist=v,now=T+timedelta(hours=36))
        self.assertNotIn("Карточка ЭТП ГПБ",h);self.assertIn("старше 36 часов",h)
        self.assertIn("не означает отсутствие закупок",h)
        h=render_tender_sections(now=T);self.assertIn("Подтверждённая подборка ГЭХ не предоставлена",h)
    def test_normal_report(self):
        r,p=fixture();s=p["geh"]["summary"]
        s["capture_status"]="verified_hash_and_database_replay"
        for k in ("original_attempt_status","recovery_state_sha256","recovery_plan_sha256","recovery_completed_at_utc"):del s[k]
        v=project(r,p);self.assertIsNone(v["recovery"])
        self.assertNotIn("нового сбора это не означает",render_tender_sections(geh_shortlist=v,now=T))
    def test_progress_no_regression_or_same_clock_mutation(self):
        v=project(*fixture());_progress({"geh_shortlist":v},{"geh_shortlist":v})
        for bad in (dict(v,receipt_sha256="5"*64),dict(v,generated_at_utc=stamp(T-timedelta(hours=1)))):
            with self.assertRaises(ValueError):_progress({"geh_shortlist":v},{"geh_shortlist":bad})
    def test_producer_bindings_reject_truncation_and_inconsistent_pins(self):
        r,p=fixture();p["geh"]["candidates"].pop();r["shortlist_signature"].pop("geh:price_request:101")
        with self.assertRaises(ValueError):project(r,p)
        for key in ("state.json","original_guarded_state.json"):
            r,p=fixture();r["source_sha256"][key]="9"*64 if key=="state.json" else "2"*64
            with self.assertRaises(ValueError):project(r,p)
        r,p=fixture();p["geh"]["summary"]["pages"]=26
        with self.assertRaises(ValueError):project(r,p)
        r,p=fixture();r["run_id"]="20260101T120000000000Z"
        with self.assertRaises(ValueError):project(r,p)
        r,p=fixture();p["geh"]["summary"]["recovery_completed_at_utc"]=stamp(T-timedelta(hours=7))
        with self.assertRaises(ValueError):project(r,p)
    def test_gap_retains_watermark_and_never_reannounces_old_report(self):
        v=project(*fixture())
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp).resolve()
            self.assertEqual(write_tender_inputs(d,{"geh_shortlist":v},T),"WRITTEN")
            self.assertEqual(write_tender_inputs(d,{},T+timedelta(minutes=1)),"WRITTEN")
            retained=json.loads((d/"owner-amc-tenders.json").read_bytes())["inputs"]["geh_shortlist"]
            self.assertEqual(retained["publication_state"],"UNAVAILABLE_AFTER_ADMISSION")
            self.assertEqual(retained["receipt_sha256"],v["receipt_sha256"])
            h=render_tender_sections(geh_shortlist=retained,now=T+timedelta(minutes=1))
            self.assertNotIn("Карточка ЭТП ГПБ",h);self.assertIn("Новая публикация ГЭХ не подтверждена",h)
            with self.assertRaises(ValueError):write_tender_inputs(d,{"geh_shortlist":v},T+timedelta(minutes=2))
            newer=copy.deepcopy(v);g=T+timedelta(minutes=2)
            newer.update(generated_at_utc=stamp(g),completed_at_utc=stamp(g),run_id=g.strftime("%Y%m%dT%H%M%S%fZ"),
                         receipt_sha256="7"*64,report_sha256="8"*64)
            self.assertEqual(write_tender_inputs(d,{"geh_shortlist":newer},g),"WRITTEN")
            with self.assertRaises(ValueError):write_tender_inputs(d,{"geh_shortlist":v},g+timedelta(minutes=1))
    def test_reader_coherent_run_and_admitted_producer(self):
        r,p=fixture()
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve();runs=root/"runs";runs.mkdir(mode=0o700)
            run=runs/r["run_id"];run.mkdir(mode=0o700)
            report=run/"commercial-watch.json";body=dump(p);r["report_json"]=str(report);r["report_json_sha256"]=sha(body);raw=dump(r)
            def write(path,b):path.write_bytes(b);path.chmod(0o600)
            write(report,body)
            for f in (run/"receipt.json",root/"last_attempt.json",root/"last_success.json"):write(f,raw)
            self.assertEqual(len(read_immutable_run(root,T,expected_receipt_sha256=sha(raw))["rows"]),2)
            write(root/"last_attempt.json",dump({"status":"blocked"}))
            with self.assertRaises(ValueError):read_immutable_run(root,T)
            write(root/"last_attempt.json",raw)
            write(run/"receipt.json",raw+b" ")
            with self.assertRaises(ValueError):read_immutable_run(root,T)
            write(run/"receipt.json",raw)
            act=root/"activation.json";pl=root/"approved.plist";write(pl,b"exact plist")
            a={"schema":"ta.commercial-watch-held-recovery-activation/1","plan_sha256":"0"*64,
               "active_plist_sha256":sha(pl.read_bytes()),"schedule_local":"06:20","kickstart":False,
               "new_vendor_capture":False,"verified_utc":stamp(T)}
            write(act,dump(a))
            kwargs=dict(logical_root=root,activation_path=act,plist_path=pl,plan_sha256="0"*64,
                        plist_sha256=sha(pl.read_bytes()),recovery_state_sha256="2"*64,recovery_plan_sha256="3"*64)
            self.assertEqual(len(read_admitted_geh(root,T,**kwargs)["rows"]),2)
            with self.assertRaises(ValueError):read_admitted_geh(root,T,**dict(kwargs,recovery_state_sha256="9"*64))
            write(pl,b"wrong plist")
            with self.assertRaises(ValueError):read_admitted_geh(root,T,**kwargs)
    def test_combined_completed_projection_accepts_bounded_counts(self):
        r,_=fixture()
        row={"source_schema":"UNVERSIONED_RECEIPT","status":"completed","run_id":r["run_id"],
             "completed_at":stamp(T),"sibur_relevant":2,"geh_relevant":2}
        data={"schema":"tender.owner-status-input/1","sionika":{"source":"SIONIKA_GEH_SIBUR_COMMERCIAL_WATCH","last_attempt":row}}
        self.assertIn("записано завершение",_combined(data,T))
        row["geh_relevant"]=-1
        with self.assertRaises(ValueError):_combined(data,T)
    def test_future_or_expired_at_source_rejected(self):
        v=project(*fixture())
        for key,value in (("observed_at_utc",stamp(T+timedelta(minutes=1))),("deadline_utc",stamp(T))):
            bad=copy.deepcopy(v);bad["rows"][0][key]=value
            with self.assertRaises(ValueError):validate_geh_shortlist(bad,T)
if __name__=="__main__":unittest.main()
