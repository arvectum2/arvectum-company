from datetime import datetime,timedelta,timezone
import unittest
from tools.company_mc_owner_tenders_view import render_tender_sections,DTR_RELEASE,DTR_READER

T=datetime(2026,12,27,10,tzinfo=timezone.utc)
def z(t):return t.isoformat().replace("+00:00","Z")
def sibur():
 old=T-timedelta(hours=6);new=old+timedelta(minutes=2)
 s={"schema":"tender.sibur-private-source-slice/2","state":"VERIFIED_PUBLIC_SNAPSHOT","source":"SIBUR_PUBLIC_LIST","source_only":True,
    "evaluated_at_utc":z(T),"run_id":"20261227T032004552813Z","oldest_observed_at_utc":z(old),"observed_at_utc":z(new),
    "source_valid_until_utc":z(old+timedelta(hours=36)),"pages_verified":21,"source_receipt_sha256":"a"*64,"normalized_sha256":"b"*64,
    "public_source_ids":100,"relevant_unexpired":1,"shortlist":1}
 return {"schema":"tender.sibur-private-shortlist/1","state":"VERIFIED_PUBLIC_SHORTLIST",
    "scope":s,"link_kind":"OFFICIAL_REGISTRY_PAGE",
    "items":[{"title":"<script>alert(1)</script>","deadline":"29.12.2026 15:00:00","deadline_precision":"exact_time",
              "url":"https://www.sibur.ru/ru/procurement/buy/?PAGEN_1=2&count=12&catMTR=all&catNMK=all","source_time_utc":z(new)}]}
def dtr():
 row={"scope":"arvectum-it","run_id":"DTR-20261227T050010Z-8e7918c6","status":"COMPLETED_WITH_ERRORS","stage":"DONE",
       "run_started_utc":"2026-12-27T05:00:10Z","last_record_change_utc":"2026-12-27T05:00:12Z","minutes_since_last_record_change":299,
       "error_present":True,"item_counts":{},"items_total":0}
 return {"schema":"tender.dtr-owner-readback/1","source":"TENDER_DTR_PG_READ_ONLY","release":DTR_RELEASE,
         "reader_sha256":DTR_READER,"status":"OBSERVED","observed_at_utc":z(T),"snapshots":{"arvectum44":row,
            "arvectum223":dict(row,scope="arvectum-it-223",run_id="DTR-20261227T050013Z-359eb63b",run_started_utc="2026-12-27T05:00:13Z",last_record_change_utc="2026-12-27T05:00:14Z")}}
def manual():
 return {"schema":"arvectum.tender.manual-public-copy-candidates/1","scope":"ARVECTUM_MANUAL_PUBLIC_COPY_NOT_DTR",
   "market_coverage":"NONE_CLAIMED","dtr_confirmed":False,"eligibility_checked":False,"official_card_checked":False,"observed_at":z(T),
   "candidates":[{"title":"Контрольный кандидат","buyer":"Учебный заказчик","law":"44-ФЗ","registry_number":"1"*19,"price_decimal":"12345.67",
    "currency":"RUB","deadline":"2027-01-12T09:00:00+03:00",
    "official_url":"https://zakupki.gov.ru/epz/order/notice/ea20/view/common-info.html?regNumber="+"1"*19,
    "copy_url":"https://tenderdata.net/notice/"+"1"*19}]}
class TenderView(unittest.TestCase):
 def test_real_scope_rows_and_unknown_dtr(self):
    s=render_tender_sections(dtr_receipt=dtr(),sibur_shortlist=sibur(),arvectum_manual=manual(),now=T)
    self.assertIn("Автоматическая выдача DTR",s);self.assertIn("автоматическая выдача не подтверждена",s)
    self.assertIn("Ручные контрольные примеры (не DTR)",s);self.assertIn("12 345.67 ₽",s)
    self.assertIn("Страница официального реестра",s);self.assertIn("&lt;script&gt;",s);self.assertNotIn("<script>",s)
    self.assertIn("поиск неполон",s)
 def test_bad_link_or_stale_never_card(self):
    for suffix in ("&extra=1","%26bad","9","#bad"):
       s=sibur();s["items"][0]["url"]+=suffix
       v=render_tender_sections(sibur_shortlist=s,now=T)
       self.assertNotIn("alert(1)",v);self.assertIn("подборка СИБУР не подтверждена",v)
    v=render_tender_sections(sibur_shortlist=sibur(),now=T+timedelta(minutes=16))
    self.assertNotIn("alert(1)",v);self.assertIn("устарел",v)
 def test_duplicate_dtr_and_manual_fake_status(self):
    a=dtr();a["snapshots"]["arvectum223"]["run_id"]=a["snapshots"]["arvectum44"]["run_id"]
    m=manual();m["dtr_confirmed"]=True
    s=render_tender_sections(dtr_receipt=a,arvectum_manual=m,now=T)
    self.assertIn("Источник не подтверждён",s);self.assertNotIn("Контрольный кандидат",s)
 def test_manual_official_link_host_and_expiry(self):
    m=manual();m["candidates"][0]["official_url"]="javascript:alert(1)"
    self.assertNotIn("Контрольный кандидат",render_tender_sections(arvectum_manual=m,now=T))
    self.assertNotIn("Контрольный кандидат",render_tender_sections(arvectum_manual=manual(),now=T+timedelta(days=30)))
 def test_no_restoration_claim_without_valid_soap_and_duplicate_sibur(self):
    self.assertNotIn("Поиск восстановлен частично",render_tender_sections(now=T))
    v=sibur();v["items"].append(v["items"][0].copy());v["scope"]["relevant_unexpired"]=2;v["scope"]["shortlist"]=2
    self.assertNotIn("alert(1)",render_tender_sections(sibur_shortlist=v,now=T))
 def test_owner_selected_control_contract_and_context(self):
    m=manual();m["selection"]="OWNER_SELECTED_TEMPORARY_CONTROL_ROWS";m["parent_sha256"]="a"*64
    self.assertNotIn("Контрольный кандидат",render_tender_sections(arvectum_manual=m,now=T))
    v=sibur();v["schema"]="tender.sibur-private-shortlist/2";v["context_kind"]="ORGANIZER_AS_PUBLISHED_NOT_BUYER"
    v["items"][0].update(organizer_as_published="Опубликованный организатор",buyer_as_published=None,price_as_published=None)
    self.assertIn("Опубликованный организатор",render_tender_sections(sibur_shortlist=v,now=T))
    v["items"][0]["buyer_as_published"]="придуманный заказчик"
    self.assertNotIn("придуманный заказчик",render_tender_sections(sibur_shortlist=v,now=T))
 def test_expired_sibur_not_displayed(self):
    s=sibur();s["items"][0]["deadline"]="27.12.2026 12:59:00"
    self.assertNotIn("alert(1)",render_tender_sections(sibur_shortlist=s,now=T))
