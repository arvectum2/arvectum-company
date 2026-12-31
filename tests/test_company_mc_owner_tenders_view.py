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
 def test_rebind_only_exact_new_release_and_same_reader(self):
    accepted=dtr()
    self.assertEqual(accepted["release"],"41d24ddf0be6b1636243b013193eb7e5ed05d270")
    html=render_tender_sections(dtr_receipt=accepted,now=T)
    self.assertIn("поиск неполон",html)
    self.assertIn("Подтверждённые автоматические карточки не получены",html)
    for key,bad in (("release","8e741462943c4e46c7f6fa41e949a89c9dccf737"),("reader_sha256","a"*64)):
      changed=dict(accepted,**{key:bad})
      rendered=render_tender_sections(dtr_receipt=changed,now=T)
      self.assertIn("Источник не подтверждён",rendered)
      self.assertNotIn("БД DTR прочитана",rendered)
 def test_dtr_health_visible_outside_diagnostics_and_separate_sionika(self):
    valid=render_tender_sections(dtr_receipt=dtr(),sibur_shortlist=sibur(),now=T)
    invalid=render_tender_sections(dtr_receipt=dict(dtr(),release="0"*40),sibur_shortlist=sibur(),now=T)
    marker='<details class="amc-tender-diagnostics">';sionika='<section id="sionika-tenders">'
    self.assertIn("Состояние запусков DTR:",valid.split(marker,1)[0])
    self.assertEqual(valid.split(marker,1)[0].count("поиск неполон"),2)
    self.assertIn("Источник не подтверждён",invalid.split(marker,1)[0])
    self.assertNotIn("БД DTR прочитана",invalid.split(marker,1)[0])
    self.assertEqual(valid.split(sionika,1)[1],invalid.split(sionika,1)[1])
    stale=render_tender_sections(dtr_receipt=dtr(),now=T+timedelta(minutes=20)).split(marker,1)[0]
    self.assertIn("Снимок чтения БД DTR устарел",stale)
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

class SiburLookupV3(unittest.TestCase):
 def v3(self):
    s=sibur();s["schema"]="tender.sibur-private-shortlist/3"
    s["context_kind"]="ORGANIZER_AS_PUBLISHED_NOT_BUYER"
    s["lookup_kind"]="PUBLISHED_PROCEDURE_NUMBER_AND_OPTIONAL_GENERIC_PORTAL"
    s["items"][0].update(organizer_as_published="Организатор из источника",
       buyer_as_published=None,price_as_published=None,procedure_number_as_published="0012345/890",
       portal_shortcut_url="https://srm.sibur.ru/",portal_shortcut_kind="OFFICIAL_SRM_PORTAL_NOT_DIRECT_CARD")
    return s
 def render(self,s,now=T):return render_tender_sections(sibur_shortlist=s,now=now)
 def assert_hidden(self,s):
    v=self.render(s);self.assertNotIn("alert(1)",v);self.assertNotIn("https://srm.sibur.ru",v)
    self.assertIn("подборка СИБУР не подтверждена",v)
 def test_v3_real_lookup_labels_and_mobile(self):
    v=self.render(self.v3())
    self.assertIn("Номер процедуры: <strong>0012345/890</strong>",v)
    self.assertIn('href="https://srm.sibur.ru/" rel="noopener noreferrer">Открыть портал СИБУР</a> (поиск по номеру; не прямая карточка)',v)
    self.assertIn("Страница официального реестра",v)
    self.assertIn('data-amc-field="link"',v)
    self.assertIn("Организатор из источника",v)
    self.assertIn("заказчик не подтверждён",v)
    self.assertIn("Цена не подтверждена",v)
    self.assertIn("допуск не проверен",v)
    self.assertNotIn("href=\"https://srm.sibur.ru/0012345",v)
 def test_v3_null_shortcut_preserves_registry_and_number(self):
    s=self.v3();s["items"][0].update(portal_shortcut_url=None,portal_shortcut_kind="UNAVAILABLE")
    v=self.render(s);self.assertIn("0012345/890",v);self.assertIn("Страница официального реестра",v)
    self.assertNotIn("Открыть портал СИБУР",v)
 def test_v3_wrong_hrefs_and_kind_hide(self):
    for u in ("https://srm.sibur.ru","https://srm.sibur.ru/0012345/890","https://srm.sibur.ru/?id=1",
              "https://srm.sibur.ru/#lookup","https://srm.sibur.ru.evil/","https://SRM.sibur.ru/",
              " https://srm.sibur.ru/","https://srm.sibur.ru/%2e","javascript:alert(42)","https://srm.sibur.ru:443/"):
       with self.subTest(u=u):
          s=self.v3();s["items"][0]["portal_shortcut_url"]=u;self.assert_hidden(s)
    for url,kind in ((None,"OFFICIAL_SRM_PORTAL_NOT_DIRECT_CARD"),("https://srm.sibur.ru/","UNAVAILABLE"),
                    ("https://srm.sibur.ru/","DIRECT_CARD")):
       s=self.v3();s["items"][0].update(portal_shortcut_url=url,portal_shortcut_kind=kind);self.assert_hidden(s)
 def test_v3_invalid_missing_duplicate_number_never_cards(self):
    for n in (None,1234,"0012345/","0012345/89/0","0012345/89\u202e","0012345/89 ","0012345/９","0012345/"+"1"*33):
       with self.subTest(n=n):
          s=self.v3();s["items"][0]["procedure_number_as_published"]=n;self.assert_hidden(s)
    s=self.v3();del s["items"][0]["procedure_number_as_published"];self.assert_hidden(s)
    s=self.v3();s["items"].append(dict(s["items"][0],title="Другой заголовок"))
    s["scope"].update(shortlist=2,relevant_unexpired=2);self.assert_hidden(s)
 def test_v3_strict_envelope_and_v2_backward_compatibility(self):
    for k in ("lookup_kind","context_kind"):
       s=self.v3();del s[k];self.assert_hidden(s)
    s=self.v3();s["extra"]=True;self.assert_hidden(s)
    s=self.v3();s["items"][0]["extra"]=True;self.assert_hidden(s)
    s=self.v3();s["schema"]="tender.sibur-private-shortlist/2";del s["lookup_kind"]
    for k in ("procedure_number_as_published","portal_shortcut_url","portal_shortcut_kind"):del s["items"][0][k]
    v=self.render(s);self.assertIn("Организатор из источника",v);self.assertNotIn("Номер процедуры:",v)
    s["items"][0]["procedure_number_as_published"]="0012345/890";self.assert_hidden(s)
    self.assertNotIn("Номер процедуры:",self.render(sibur()))
 def test_v3_stale_unavailable_and_expired_never_display_lookup(self):
    v=self.render(self.v3(),T+timedelta(minutes=16));self.assertNotIn("0012345/890",v);self.assertIn("устарел",v)
    for state in ("STALE","UNAVAILABLE"):
       s=self.v3();s.update(state=state,items=None)
       v=self.render(s);self.assertNotIn("0012345/890",v);self.assertNotIn("Открыть портал СИБУР",v)
    s=self.v3();s["items"][0]["deadline"]="27.12.2026 12:59:00"
    v=self.render(s);self.assertNotIn("0012345/890",v);self.assertNotIn("Открыть портал СИБУР",v)
 def test_v3_fourteen_frozen_rows_and_no_extra_link(self):
    s=self.v3();s["scope"].update(shortlist=14,relevant_unexpired=45)
    s["items"]=[dict(s["items"][0],title="Контрольная позиция "+str(i),procedure_number_as_published="0012345/"+str(i))
                for i in range(14)]
    v=self.render(s)
    self.assertIn("Показано 14 из 14",v)
    self.assertEqual(v.count("Номер процедуры:"),14)
    self.assertEqual(v.count("Страница официального реестра"),14)
    self.assertEqual(v.count('href="https://srm.sibur.ru/"'),14)
    self.assertEqual(v.count('<th scope="row" role="rowheader">'),14)
