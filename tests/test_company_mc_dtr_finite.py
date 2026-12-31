"""Synthetic coverage, custody, exact member receipts and view tests."""
import copy,hashlib,os,tempfile,unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from unittest.mock import patch
from tools import company_mc_dtr_finite as f
from tools.company_mc_dtr_active_shortlist import canonical,sha
from tools.company_mc_owner_tenders_view import render_tender_sections
from tests.test_company_mc_dtr_active_shortlist import wire,parse,row,T,OBS
from tests.test_company_mc_owner_tenders_view import dtr,sibur

NOW=datetime(2026,12,31,8,15,tzinfo=timezone.utc)
def base():
    rows=[dict(slice=n,status="MISSING",listed=0,verified=0,pending=0,review=0,documents=0) for n in sorted(f.CELLS)]
    seed=next(r for r in rows if r["slice"]==f.SEED)
    seed.update(status="VERIFIED",listed=8,distinct=8,verified=8,documents=789,rejected_members=0,receipt_chain_sha256="66ee069409a8600d0bbd4beebf74b1fc823e3c76fb656b95747da8526d92ca5c")
    stamp=(NOW-timedelta(minutes=10)).isoformat()
    return dict(schema="tender.dtr-soap-owner-latest/1",status="PASS",plan_sha256=f.PLAN_PIN,
      finite_group_admission_sha256=f.ADMISSION_PIN,finite_group_source_manifest_sha256=f.SOURCE_PIN,
      predecessor_latest_sha256=f.PREDECESSOR,scope=copy.deepcopy(f.SCOPE),closed_through="2026-12-30",
      current_market_complete=False,tick_at_utc=stamp,observed_at_utc=stamp,publication_utc=stamp,
      daily_tick_used_utc=1,daily_tick_cap=48,governor_cap=2,
      finite_group_ledger={f.SEED:"b"*64},coverage=dict(cells=rows,states={"MISSING":15,"VERIFIED":1},
      documents=789,verified_archives=8,pending_archives=0))
def private(p,data):
    p.write_bytes(data);p.chmod(0o600)
class Finite(unittest.TestCase):
    def test_scope_counters_and_seed(self):
        self.assertEqual(len(f._coverage(base(),NOW)[3]),16)
        cases=[
            lambda v:v.update(current_market_complete=True),
            lambda v:v.update(tick_at_utc=(NOW+timedelta(seconds=1)).isoformat()),
            lambda v:v.update(predecessor_latest_sha256="a"*64),
            lambda v:v["coverage"].update(documents=790),
            lambda v:v["coverage"].update(states={"VERIFIED":16}),
            lambda v:v["coverage"]["cells"].append(v["coverage"]["cells"][0]),
            lambda v:v["coverage"]["cells"][0].update(slice="PRIZ-2026-12-29-99"),
            lambda v:v["finite_group_ledger"].update({"PRIZ-2026-12-29-78":"a"*64}),
            lambda v:next(x for x in v["coverage"]["cells"] if x["slice"]==f.SEED).update(receipt_chain_sha256="a"*64)]
        for change in cases:
            q=base();change(q)
            with self.subTest(change=change),self.assertRaises(ValueError):f._coverage(q,NOW)
    def test_closed_day_civil_midnight_and_unchanged_scope(self):
        for at,closed,allowed in (
            (datetime(2026,12,31,20,59,tzinfo=timezone.utc),"2026-12-30",True),
            (datetime(2026,12,31,21,0,tzinfo=timezone.utc),"2026-12-30",True),
            (datetime(2026,12,31,23,59,tzinfo=timezone.utc),"2026-12-30",True),
            (datetime(2027,1,1,0,0,tzinfo=timezone.utc),"2026-12-31",True),
            (datetime(2027,1,1,23,59,tzinfo=timezone.utc),"2026-12-31",True),
            (datetime(2027,1,2,0,0,tzinfo=timezone.utc),"2027-01-01",False)):
            v=base();stamp=at.isoformat();v.update(tick_at_utc=stamp,observed_at_utc=stamp,publication_utc=stamp,closed_through=closed)
            with self.subTest(at=at):
                if allowed:
                    self.assertEqual(len(f._coverage(v,at)[3]),16)
                    self.assertEqual(v["scope"]["last_allowed_day"],"2026-12-30")
                    forged=copy.deepcopy(v);forged["closed_through"]="2026-12-31" if closed=="2026-12-30" else "2026-12-30"
                    with self.assertRaises(ValueError):f._coverage(forged,at)
                else:
                    with self.assertRaises(ValueError):f._coverage(v,at)
    def test_attempt_exact_binding_publication_and_status(self):
        observed=NOW-timedelta(minutes=10);published=NOW-timedelta(minutes=5)
        last=(b"",{"status":"PASS"},observed,observed,published)
        ok={"schema":"tender.dtr-soap-shadow-attempt/1","current_market_complete":False,
            "status":"PASS","observed_at_utc":published.isoformat()}
        self.assertEqual(f._attempt_state(ok,last,NOW,[]),"OBSERVED")
        for q in (dict(ok,observed_at_utc=(published-timedelta(seconds=1)).isoformat()),
                  dict(ok,status="NO_WORK"),dict(ok,status="HOLD")):
            self.assertEqual(f._attempt_state(q,last,NOW,[]),"DATED_ONLY")
        for marker in ("HOLD","STOP"):
            self.assertEqual(f._attempt_state(ok,last,NOW,[marker]),"DATED_ONLY")
        self.assertEqual(f._attempt_state(ok,last,NOW+timedelta(hours=1),[]),"DATED_ONLY")
        for q in (dict(ok,unexpected=True),dict(ok,current_market_complete=True),dict(ok,status=True),
                  dict(ok,observed_at_utc=(NOW+timedelta(seconds=1)).isoformat())):
            with self.assertRaises(ValueError):f._attempt_state(q,last,NOW,[])
    def test_private_snapshot_and_drift(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp).resolve();p.chmod(0o700)
            q=p/'ok';private(q,b'ab');s=f.Snapshot();self.assertEqual(s.read(q),b'ab');s.stable()
            q.write_bytes(b'cd')
            with self.assertRaises(ValueError):s.stable()
            q.chmod(0o644)
            with self.assertRaises(ValueError):f.Snapshot().read(q)
            q.chmod(0o600);link=p/'hard';os.link(q,link)
            with self.assertRaises(ValueError):f.Snapshot().read(q)
            link.unlink();link.symlink_to(q)
            with self.assertRaises(OSError):f.Snapshot().read(link)
    def test_member_roster_and_blob_presence(self):
        with tempfile.TemporaryDirectory() as temp:
            q=Path(temp).resolve();q.chmod(0o700)
            for d in (q/'store',q/'store/cells',q/'store/blobs',q/'store/cells'/f.SEED):d.mkdir(mode=0o700)
            d=q/'store/cells'/f.SEED
            intent=canonical({"slice":f.SEED,"attempt_utc":"2026-12-31T08:00:00+00:00"})
            sealed=b"synthetic opaque listing"
            listing=canonical({"schema":2,"intent_sha256":sha(intent),"sealed_sha256":sha(sealed),"listed_count":2,"distinct_count":2})
            blob=b"synthetic archive"
            expected={"index":1,"listing_sha256":sha(listing),"url_sha256":"a"*64}
            transfer={**expected,"archive_sha256":sha(blob)}
            e={**transfer,"xml_documents_inspected":3,"rejected_members":0,"rejection_chain_sha256":sha(b"")}
            raw={"intent.json":intent,"listing-v2.json":listing,"listing.sealed":sealed,"archive-00000001.intent":canonical(expected),"archive-00000001.transfer.json":canonical(transfer),"archive-00000001.json":canonical(e)}
            for n,b in raw.items():private(d/n,b)
            private(q/'store/blobs'/sha(blob),blob)
            ledger={f.SEED:sha(canonical({n:{"size":len(b),"sha256":sha(b)} for n,b in raw.items()}))}
            row={"status":"PENDING","listed":2,"distinct":2,"verified":1,"documents":3,"receipt_chain_sha256":sha(canonical(e))}
            s=f.Snapshot();f._verify_store(s,q,{"finite_group_ledger":ledger},{f.SEED:row});s.stable()
            with self.assertRaises(ValueError):f._verify_store(f.Snapshot(),q,{"finite_group_ledger":ledger},{f.SEED:dict(row,documents=4)})
            (q/'store/blobs'/sha(blob)).unlink()
            with self.assertRaises(FileNotFoundError):f._verify_store(f.Snapshot(),q,{"finite_group_ledger":ledger},{f.SEED:row})
    def test_unavailable_fails_closed(self):
        self.assertEqual(f.read_finite({},NOW),{"state":"UNAVAILABLE"})
        self.assertEqual(f.read_finite({"schema":"company.mc.dtr-finite-reader-policy/1","stage_root":"/absent","r3_root":"/absent"},NOW),{"state":"UNAVAILABLE"})
    def test_explicit_archival_table_old_preserved_and_stale(self):
        r,b=wire();archive=parse(r,b)
        finite={"state":"OBSERVED","observed_at_utc":OBS.isoformat(),"coverage":{"verified":2,"pending":2,"missing":12,"documents":1253},"archive":archive}
        html=render_tender_sections(dtr_finite=finite,dtr_active_export=archive,now=T)
        self.assertIn("2/16 групп",html);self.assertIn("Не весь рынок",html);self.assertIn("Предыдущий архивный срез",html)
        self.assertIn("Synthetic service",html)
        current,legacy=html.split("Предыдущий архивный срез",1)
        self.assertNotIn("Последняя попытка публикации",current)
        self.assertIn("Последняя попытка публикации",legacy)
        old=render_tender_sections(dtr_finite=finite,dtr_active_export=archive,now=T+timedelta(hours=1))
        self.assertIn("новый результат не подтверждён",old)
        q=copy.deepcopy(finite);q["coverage"]["verified"]=16
        bad=render_tender_sections(dtr_finite=q,dtr_active_export=archive,now=T)
        self.assertIn("Текущий групповой архивный поиск не подтверждён",bad)
        self.assertNotIn("16/16 групп",bad)
        absent=render_tender_sections(dtr_finite={"state":"UNAVAILABLE"},dtr_active_export=archive,now=T)
        self.assertIn("Synthetic service",absent)
        self.assertIn("Сохранён прежний датированный срез",absent)
    def test_operator_summary_counts_not_technical_and_legacy_diagnostics_preserved(self):
        review=row(state="NEEDS_REVIEW",review_reasons=["PRICE_UNCONFIRMED"],price_rub=None,
                   registry_number="1"*19,official_url="https://zakupki.gov.ru/epz/order/notice/ea20/view/common-info.html?regNumber="+"1"*19)
        r,b=wire([row(),review]);archive=parse(r,b)
        finite={"state":"OBSERVED","observed_at_utc":OBS.isoformat(),"coverage":{"verified":3,"pending":2,"missing":11,"documents":1308},"archive":archive}
        html=render_tender_sections(dtr_finite=finite,dtr_active_export=archive,dtr_receipt=dtr(),dtr_partial_attempt={},sibur_shortlist=sibur(),now=T)
        visible=html.split('Предыдущий архивный срез',1)[0]
        self.assertIn('Архивный поиск: охват неполный',visible)
        self.assertIn('3/16 групп',visible);self.assertIn('1 отобрано, 1 требуют проверки',visible)
        self.assertNotIn('XML',visible);self.assertNotIn('Состояние запусков DTR:',visible);self.assertNotIn('Проверка архивов:',visible)
        diag=html.split('Состояние источников и диагностика',1)[1]
        self.assertIn('1308',diag);self.assertIn('XML',diag);self.assertIn('Состояние запусков DTR:',diag);self.assertIn('Проверка архивов:',diag)
        before=render_tender_sections(dtr_active_export=archive,sibur_shortlist=sibur(),now=T)
        self.assertEqual(html.split('<section id="sionika-tenders">',1)[1],before.split('<section id="sionika-tenders">',1)[1])
        stale=render_tender_sections(dtr_finite=finite,now=T+timedelta(hours=1))
        self.assertIn('data-amc-finite-observation="dated"',stale);self.assertIn('В обработке на дату среза',stale)
        self.assertNotIn('Предыдущий архивный срез',stale)
        finite["coverage"]={"verified":16,"pending":0,"missing":0,"documents":9999}
        full=render_tender_sections(dtr_finite=finite,now=T)
        self.assertIn('Проверены все 16 групп ограниченного архивного плана',full);self.assertIn('Не весь рынок',full)
        unavailable=render_tender_sections(dtr_finite={"state":"UNAVAILABLE"},now=T)
        self.assertIn('Прежний подтверждённый срез недоступен',unavailable);self.assertNotIn('Сохранён прежний датированный срез',unavailable)
    def test_counts_follow_displayed_nonexpired_rows_only(self):
        r,b=wire();archive=parse(r,b);q={"state":"DATED_ONLY","observed_at_utc":OBS.isoformat(),"coverage":{"verified":2,"pending":2,"missing":12,"documents":1253},"archive":archive}
        html=render_tender_sections(dtr_finite=q,now=T+timedelta(days=4))
        self.assertIn('0 отобрано, 0 требуют проверки',html);self.assertNotIn('Synthetic service',html)
        self.assertIn('это не означает отсутствие закупок',html)
    def test_no_verified_archive_never_reports_known_zero_candidates(self):
        from tools.company_mc_dtr_active_shortlist import PROFILE_LAWS
        r,b=wire([],missing223=False);r["status"]="PARTIAL_OR_REVIEW"
        for cell,p in zip(r["cells"],PROFILE_LAWS):
            cell["status"]="MISSING"
            r["profile_coverage"]["profiles"][p].update(state="INCOMPLETE_SCOPE",verified_cells=0,counts=None,scope_sha256=sha(canonical([cell])))
        v=parse(r,b);q={"state":"DATED_ONLY","observed_at_utc":OBS.isoformat(),"coverage":{"verified":0,"pending":0,"missing":16,"documents":0},"archive":v}
        html=render_tender_sections(dtr_finite=q,now=T)
        self.assertIn('Подборка неизвестна: подтверждённых архивных срезов нет',html);self.assertNotIn('0 отобрано',html)
if __name__=="__main__":unittest.main()
