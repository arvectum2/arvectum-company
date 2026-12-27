"""Offline synthetic contract tests. Actual native receipts remain private."""
import copy,json,os,tempfile,unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta
from tools.company_mc_dtr_active_shortlist import (
    PROFILE_LAWS,CEILINGS,FLAGS,sha,canonical,parse_export,read_active_export,validate_projection
)
from tools.company_mc_owner_tenders_view import render_tender_sections
from tools.company_mc_owner_tender_snapshot import write_tender_inputs

T=datetime(2026,12,27,11,tzinfo=timezone.utc)
OBS=T-timedelta(minutes=1)

def row(**overrides):
    r=dict(state="OBSERVED_CANDIDATE",profile="arvectum-it",law="44fz",
        registry_number="0"*19,title="Synthetic service",buyer="Synthetic buyer",
        published_utc=(OBS-timedelta(days=2)).isoformat(),deadline_utc=(OBS+timedelta(days=3)).isoformat(),
        price_rub="60000.00",official_url="https://zakupki.gov.ru/epz/order/notice/ea20/view/common-info.html?regNumber="+"0"*19,
        official_live_status="UNVERIFIED",eligibility="UNVERIFIED",revision=1,notice_sha256="a"*64,
        filter_result="IN",procedure_type_state="COMPETITIVE",review_reasons=[])
    r.update(overrides);return r

def wire(rows=None,at=OBS,missing223=True):
    if rows is None:rows=[row()]
    cells=[{"slice":"PRIZ-2026-12-25-78","status":"VERIFIED"},{"slice":"RI223-2026-12-25-77","status":"VERIFIED"}]
    by={p:[cells[i]] for i,p in enumerate(PROFILE_LAWS)}
    counters={p:{"observed":sum(x["profile"]==p and x["state"]=="OBSERVED_CANDIDATE" for x in rows),
        "needs_review":sum(x["profile"]==p and x["state"]=="NEEDS_REVIEW" for x in rows)} for p in PROFILE_LAWS}
    broad={p:{"screened":10,"in":4,"out":6} for p in PROFILE_LAWS}
    profiles={}
    for p,law in PROFILE_LAWS.items():
        missing=p=="arvectum-it-223" and missing223
        profiles[p]=dict(law=law,state="INCOMPLETE_SCOPE" if missing else "OBSERVED_SCOPE_ONLY",
           planned_cells=1,verified_cells=1,revision_holds=int(missing),rejected_members=0,
           scope_sha256=sha(canonical(by[p])),counts=None if missing else broad[p],
           current_market_complete=False,cancellation_scope_verified=False)
    raw=b"".join(canonical(x) for x in rows)
    report=dict(status="PARTIAL_OR_REVIEW" if missing223 else "OBSERVED_SCOPE_SCREENED",
        current_market_complete=False,cancellation_scope_verified=False,cells=cells,documents=20,selected=20,
        revision_holds=int(missing223),rejected_members=0,profiles=broad,screened_sha256="c"*64,
        profile_coverage=dict(schema="tender.dtr-soap-profile-coverage/1",current_market_complete=False,
                              observed_at_utc=at.isoformat(),profiles=profiles),
        active_shortlist=dict(schema="tender.dtr-soap-active-shortlist/1",sha256=sha(raw),observed_at_utc=at.isoformat(),
            retention="SOURCE_HISTORICAL_CELLS_IN_SCOPE_UNTIL_DEADLINE",observed_counts=counters,
            max_price_rub_by_profile=dict(CEILINGS),**{x:False for x in FLAGS}))
    return report,raw

def parse(r,b,at=T):return parse_export(canonical(r),b,sha(canonical(r)),at)

class DtrActive(unittest.TestCase):
    def test_actual_scope_not_market_and_true_table(self):
        report,raw=wire();v=parse(report,raw)
        body=render_tender_sections(dtr_active_export=v,now=T)
        for t in ("Synthetic service","Synthetic buyer","60 000.00 ₽","Карточка ЕИС","НМЦ до 2 млн ₽","Охват неполный","Не разрешены версии извещений: 1","не полная выдача рынка"):
            self.assertIn(t,body)
        self.assertNotIn("Ручные контрольные примеры",body)
        self.assertTrue(all(v[k] is False for k in FLAGS))
    def test_missing_or_forged_source_never_becomes_current(self):
        report,raw=wire()
        for mutation in (lambda r:r["active_shortlist"].pop("max_price_rub_by_profile"),
              lambda r:r["active_shortlist"]["max_price_rub_by_profile"].update({"arvectum-it":"20000000"}),
              lambda r:r["active_shortlist"].update(current_market_complete=True),
              lambda r:r["profile_coverage"]["profiles"]["arvectum-it-223"].update(counts={"screened":0,"in":0,"out":0}),
              lambda r:r["profile_coverage"]["profiles"]["arvectum-it"].update(scope_sha256="f"*64),
              lambda r:r["active_shortlist"]["observed_counts"]["arvectum-it"].update(observed=2)):
            q=copy.deepcopy(report);mutation(q)
            with self.assertRaises(ValueError):parse(q,raw)
        with self.assertRaises(ValueError):parse_export(canonical(report),raw,"f"*64,T)
        with self.assertRaises(ValueError):parse(report,raw+b" ")
        v=parse(report,raw);v["rows"][0]["title"]="Edited even though still printable"
        with self.assertRaises(ValueError):validate_projection(v,T)
        v=parse(report,raw);v["rows"][0]["title"]="<script>fake</script>"
        v["rows"][0]["official_url"]="https://example.invalid"
        out=render_tender_sections(dtr_active_export=v,now=T)
        self.assertNotIn("example.invalid",out);self.assertIn("Срез архива не подтверждён.",out)
    def test_money_ceiling_unknown_review_and_expired(self):
        r,b=wire([row(price_rub="2000000.01")])
        with self.assertRaises(ValueError):parse(r,b)
        r,b=wire([row(price_rub=None,state="NEEDS_REVIEW",review_reasons=["PRICE_UNCONFIRMED"])])
        out=render_tender_sections(dtr_active_export=parse(r,b),now=T)
        self.assertIn("Отдельно: требуется проверка данных",out)
        self.assertIn("Не подтверждена",out)
        r,b=wire();v=parse(r,b)
        out=render_tender_sections(dtr_active_export=v,now=T+timedelta(days=4))
        self.assertNotIn("Synthetic service",out);self.assertIn("Не показаны карточки с истёкшим указанным сроком: 1",out)
    def test_no_duplicates_or_unbound_source_links(self):
        for rows in ([row(),row()], [row(official_url=row()["official_url"]+"&extra=1")], [row(official_live_status="VERIFIED")],
                     [row(deadline_utc=OBS.isoformat())],[row(procedure_type_state="COMPETITIVE",review_reasons=["METHOD_UNCONFIRMED"])]):
            r,b=wire(rows)
            with self.assertRaises(ValueError):parse(r,b)
    def test_empty_scoped_does_not_claim_market_empty(self):
        r,b=wire([],missing223=False);v=parse(r,b)
        h=render_tender_sections(dtr_active_export=v,now=T)
        self.assertIn("это не означает отсутствие закупок",h)
        self.assertIn("В проверенном объёме 10 извещений",h)
    def test_no_verified_cells_is_unknown_not_zero(self):
        r,b=wire([],missing223=False)
        r["status"]="PARTIAL_OR_REVIEW"
        for cell,p in zip(r["cells"],PROFILE_LAWS):
            cell["status"]="MISSING"
            r["profile_coverage"]["profiles"][p].update(state="INCOMPLETE_SCOPE",verified_cells=0,counts=None,scope_sha256=sha(canonical([cell])))
        h=render_tender_sections(dtr_active_export=parse(r,b),now=T)
        self.assertIn("Ни один запланированный срез не подтверждён; подборка неизвестна.",h)
        self.assertNotIn("В подтверждённых срезах нет открытых",h)
    def test_private_files_and_atomic_clock_regression(self):
        r,b=wire()
        with tempfile.TemporaryDirectory() as x:
            p=Path(x).resolve();p.chmod(0o700)
            for n,data in (("REPORT.json",canonical(r)),("active-shortlist.jsonl",b)):
                q=p/n;q.write_bytes(data);q.chmod(0o600)
            v=read_active_export(p,sha(canonical(r)),T)
            self.assertEqual(v["rows"],[row()])
            (p/"active-shortlist.jsonl").chmod(0o644)
            with self.assertRaises(ValueError):read_active_export(p,sha(canonical(r)),T)
            self.assertEqual(write_tender_inputs(p,{"dtr_active_export":v},T),"WRITTEN")
            before=(p/"owner-amc-tenders.json").read_bytes()
            old,oldb=wire(at=OBS-timedelta(seconds=20));prior=parse(old,oldb)
            with self.assertRaises(ValueError):write_tender_inputs(p,{"dtr_active_export":prior},T+timedelta(seconds=1))
            self.assertEqual((p/"owner-amc-tenders.json").read_bytes(),before)

if __name__=="__main__":unittest.main()
