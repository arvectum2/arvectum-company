"""Synthetic-only owner form flow. No live service or data."""
import hashlib,io,unittest
from dataclasses import replace
from email.message import Message
from html.parser import HTMLParser
from urllib.parse import urlencode
from unittest.mock import Mock,patch
from tools import company_mc_owner_server as S
from tools import company_mc_owner_registry as R

class FixtureService:
    """No persistence or production adapter; test command contract only."""
    def __init__(self):self.t={};self.c={};self.idem={};self.calls=[];self.reads=0;self.history=[]
    def snapshot(self):
        self.reads+=1
        return R.RegistrySnapshot("Тестовая организация",tuple(self.t.values()),tuple(self.c.values()),True)
    def execute(self,x):
        self.calls.append(x)
        if x.idempotency_key in self.idem:
            old,result=self.idem[x.idempotency_key]
            if old!=x:raise R.RegistryConflict()
            return result
        d=self.t if x.entity=="tender" else self.c;v=x.values
        if x.action=="CREATE":
            rid=("test-deal-" if x.entity=="tender" else "test-contract-")+str(len(d)+1)
            if x.entity=="tender":r=R.TenderCard(rid,1,v["title"],v["buyer"],source=v["source"],law=v["law"],reported_procedure_id=v["reported_procedure_id"],lot_id=v["lot_id"],service_kind=v["service_kind"],awm_preparation_allowed=v["service_kind"]=="WEB_MAINTENANCE",nmc_kopecks=v["nmc_kopecks"],notes=v["notes"],complaint_status=v["complaint_status"])
            else:r=R.ContractCard(rid,1,v["title"],v["customer"],number=v["number"],amount_kopecks=v["amount_kopecks"],notes=v["notes"])
        else:
            rid=x.record_id;r=d[rid]
            if r.revision!=x.expected_revision:raise R.RegistryConflict()
            kw={"revision":r.revision+1}
            if x.action=="EDIT":
                kw.update({k:i for k,i in v.items() if k in r.__dataclass_fields__})
            elif x.action=="RECORD_SUBMITTED":kw.update(offer_kopecks=v["offer_kopecks"],submitted_date=v["submitted_date"],submitted=v["submitted"])
            elif x.action=="RECORD_DECISION":kw["decision"]=v["decision"]
            elif x.action=="RECORD_OUTCOME":
                kw.update(outcome=v["outcome"],outcome_date=v["outcome_date"],award_kopecks=v["award_kopecks"])
            elif x.action=="REQUEST_AWM_PREPARE":
                if r.outcome!="WON" or not r.awm_preparation_allowed:raise R.RegistryConflict()
                cid="prep-"+rid
                if cid not in self.c:self.c[cid]=R.ContractCard(cid,1,r.title,r.buyer,linked_deal_id=rid,linked_lot_id=r.lot_id,signed_state="DRAFT",phase="PREPARATION")
                kw.update(handoff_state="CREATED",handoff_contract_id=cid)
            elif x.action=="RECORD_PHASE":kw.update(phase=v["phase"])
            elif x.action=="RECORD_SIGNATURE":kw.update(signed_state=v["signed_state"],signed_date=v["signed_date"])
            elif x.action in ("ARCHIVE","RESTORE"):kw.update(archived=x.action=="ARCHIVE",archive_date="2026-01-01" if x.action=="ARCHIVE" else None)
            r=replace(r,**kw)
        r=replace(r,history=r.history+(R.RegistryEvent(r.revision,x.action,None,str(v.get("reason",""))),))
        d[rid]=r;result=R.RegistryResult(rid,r.revision,getattr(r,"handoff_state",None));self.idem[x.idempotency_key]=(x,result);self.history.append(x);return result
class Forms(HTMLParser):
    def __init__(self,b):
        super().__init__();self.forms=[];self.form=None;self.feed(b.decode())
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="form" and a.get("method")=="post":self.form={};self.forms.append(self.form)
        if tag=="input" and self.form is not None and a.get("type")=="hidden":self.form[a["name"]]=a["value"]
    def handle_endtag(self,tag):
        if tag=="form":self.form=None
class RegistryUI(unittest.TestCase):
    def setUp(self):
        self.service=FixtureService();self.host="owner.test.ts.net:9446";self.login="owner@test.invalid"
        self.cfg={"host":self.host,"owner_login_sha256":hashlib.sha256(self.login.encode()).hexdigest()}
        self.handler=S.handler_for(self.cfg,self.service)
    def req(self,method="GET",path="/registry",auth=True,origin=True,body=None,handler=None):
        h=object.__new__(handler or self.handler);h.path=path;h.command=method;h.wfile=io.BytesIO();h.rfile=io.BytesIO(body or b"");h.connection=Mock()
        h.headers=Message();h.headers["Host"]=self.host
        if auth:h.headers["Tailscale-User-Login"]=self.login
        if origin:h.headers["Origin"]="https://"+self.host
        if body is not None:h.headers["Content-Type"]="application/x-www-form-urlencoded";h.headers["Content-Length"]=str(len(body))
        out={};h.send_response=lambda c:out.update(code=c);h.send_header=lambda k,v:out.update({k:v});h.end_headers=lambda:None
        getattr(h,"do_"+method)();return out,h.wfile.getvalue()
    def form(self,entity,action,rid=""):
        h,b=self.req();self.assertEqual(h["code"],200)
        return next(x for x in Forms(b).forms if x["entity"]==entity and x["action"]==action and x["record_id"]==rid)
    def post(self,f,v,**kw):return self.req("POST",body=urlencode(f|v).encode(),**kw)[0]
    def create(self):
        f=self.form("tender","CREATE");v=dict(title="Сайт <script>test</script>",buyer="Тестовый заказчик",source="ЕИС",law="44",reported_procedure_id="fixture",service_kind="WEB_MAINTENANCE",lot_id="1",source_url="https://example.invalid/notice",reported_eis_url="",reported_etp_url="",nmc="120000",notes="",complaint_status="")
        self.assertEqual(self.post(f,v)["code"],303);return next(iter(self.service.t))
    def test_full_manual_flow_and_idempotent_handoff(self):
        rid=self.create();f=self.form("tender","EDIT",rid)
        v=dict(title="Исправленная тестовая закупка",buyer="Тестовый заказчик",source="ЕИС",lot_id="1",source_url="",reported_eis_url="",reported_etp_url="",reported_procedure_id="fixture",service_kind="WEB_MAINTENANCE",nmc="110000.25",notes="Ручная правка",complaint_status="На рассмотрении (тест)")
        self.assertEqual(self.post(f,v)["code"],303);self.assertEqual(self.service.t[rid].nmc_kopecks,11000025)
        self.assertEqual(self.post(f,v|{"title":"другая"})["code"],409)
        sub=self.form("tender","RECORD_SUBMITTED",rid);self.assertEqual(self.post(sub,dict(offer="60000",submitted_date="2026-01-01",reason="Тест",attest="1"))["code"],303)
        win=self.form("tender","RECORD_OUTCOME",rid);vals=dict(outcome="WON",outcome_date="2026-01-02",award="55000.25",reason="Тест",attest="1")
        self.assertEqual(self.post(win,vals)["code"],303);self.assertEqual(self.post(win,vals)["code"],303)
        self.assertEqual(len(self.service.c),0)
        prep=self.form("tender","REQUEST_AWM_PREPARE",rid);pv=dict(reason="Тест",attest="1");self.assertEqual(self.post(prep,pv)["code"],303);self.assertEqual(self.post(prep,pv)["code"],303)
        self.assertEqual(len(self.service.c),1);c=next(iter(self.service.c.values()));self.assertEqual((c.phase,c.signed_state,c.activation_state),("PREPARATION","DRAFT","NOT_REQUESTED"))
        ar=self.form("tender","ARCHIVE",rid);self.assertEqual(self.post(ar,dict(reason="Архив",attest="1"))["code"],303)
        rr=self.form("tender","RESTORE",rid);self.assertEqual(self.post(rr,dict(reason="Возврат",attest="1"))["code"],303)
        self.assertEqual(len(self.service.history),7);self.assertEqual(len(self.service.c),1)
        _,html=self.req();self.assertIn("История изменений".encode(),html);self.assertIn("Открыть подготовку договора".encode(),html)
    def test_search_and_full_cohort_sort_read_only(self):
        rows=(R.TenderCard("id-z",1,"Тест Север","Клиент",reported_procedure_id="TEST-1",nmc_kopecks=200),
              R.TenderCard("id-a",1,"Тест Юг","Клиент",reported_procedure_id="TEST-2",nmc_kopecks=200),
              R.TenderCard("id-b",1,"Тест Юг","Клиент",reported_procedure_id="TEST-3",nmc_kopecks=100),
              R.TenderCard("id-u",1,"Нет суммы","Иной",archived=True))
        self.service.t={r.deal_id:r for r in rows}
        asc=R.registry_tender_rows(rows,R.parse_registry_query("sort=nmc"))
        desc=R.registry_tender_rows(rows,R.parse_registry_query("sort=nmc&direction=desc"))
        self.assertEqual([r.deal_id for r in asc],["id-b","id-a","id-z","id-u"])
        self.assertEqual([r.deal_id for r in desc],["id-a","id-z","id-b","id-u"])
        h,b=self.req(path="/registry?"+urlencode({"q":"тест юг","sort":"nmc","direction":"desc","archive":"active"}))
        self.assertEqual(h["code"],200);self.assertIn(b'id="tender-id-a"',b);self.assertIn(b'id="tender-id-b"',b)
        self.assertNotIn(b'id="tender-id-z"',b);self.assertTrue(b.index(b'id="tender-id-a"')<b.index(b'id="tender-id-b"'))
        self.assertIn("Найдено 2 из 4".encode(),b)
        h,b=self.req(path="/registry?archive=archived");self.assertIn(b'id="tender-id-u"',b);self.assertNotIn(b'id="tender-id-a"',b)
        reads=self.service.reads
        for path in ("/registry?sort=nmc&sort=offer","/registry?q=%FF","/registry?organization=sionika","/registry?sort=bogus"):
            self.assertEqual(self.req(path=path)[0]["code"],400)
        self.assertEqual(self.req(path="/registry?sort=nmc",auth=False)[0]["code"],403)
        self.assertEqual(self.service.reads,reads);self.assertEqual(self.service.calls,[])
        html=R.render_registry(self.service.snapshot(),b"x"*32,__import__("datetime").datetime.now(__import__("datetime").timezone.utc),analysis_enabled=True)
        self.assertIn('href="/registry/analysis?deal_id=id-a"',html)
    def test_referrer_policy_for_owner_mutation_forms_only(self):
        h,_=self.req()
        self.assertEqual(h["Referrer-Policy"],"same-origin")
        self.assertIn("form-action 'self'",h["Content-Security-Policy"])
        with patch.object(S,"read_owner_body",return_value=b"<main></main>"):
            h,_=self.req(path="/")
            self.assertEqual(h["Referrer-Policy"],"no-referrer")
        h,_=self.req(auth=False)
        self.assertEqual(h["Referrer-Policy"],"no-referrer")
        self.assertEqual(self.req("POST",origin=False,body=b"x")[0]["code"],403)
        self.assertEqual(self.service.calls,[])
    def test_auth_origin_csrf_and_expired_or_duplicate_no_mutation(self):
        h,_=self.req(auth=False);self.assertEqual(h["code"],403);self.assertEqual(self.service.reads,0)
        f=self.form("tender","CREATE");v=dict(title="Тест",buyer="Тест",source="",law="UNKNOWN",reported_procedure_id="",service_kind="UNKNOWN",lot_id="",source_url="",reported_eis_url="",reported_etp_url="",nmc="",notes="",complaint_status="")
        for kw in ({"auth":False},{"origin":False}):self.assertEqual(self.post(f,v,**kw)["code"],403)
        for patcher in ({"csrf":"0"*64},{"expected_revision":"1"},{"expires":"0"},{"action":"ARCHIVE"}):
            self.assertEqual(self.post(f|patcher,v)["code"],400)
        h,_=self.req("POST",body=urlencode(f|v).encode()+b"&title=again");self.assertEqual(h["code"],400)
        self.assertEqual(self.service.calls,[])
    def test_current_default_remains_read_only_and_escape(self):
        old=S.handler_for(self.cfg);h,_=self.req(handler=old);self.assertEqual(h["code"],404)
        self.assertEqual(self.req("POST",handler=old,body=b"x")[0]["code"],405)
        rid=self.create();h,b=self.req();self.assertIn(b"&lt;script&gt;",b);self.assertNotIn(b"<script>",b)
        self.assertIn("form-action 'self'",h["Content-Security-Policy"]);self.assertEqual(h["Cache-Control"],"no-store")
        with patch.object(S,"read_owner_body",return_value=b"<main></main>"):
            h,b=self.req(path="/");self.assertIn(b'href="/registry"',b);self.assertIn("form-action 'none'",h["Content-Security-Policy"])
    def test_contract_create_edit_and_separate_phase_no_monitor_authority(self):
        f=self.form("contract","CREATE");v=dict(title="Тест",customer="Тест",number="",amount="100",start_date="2026-01-01",end_date="2026-02-01",signed_date="",notes="")
        self.assertEqual(self.post(f,v)["code"],303);cid=next(iter(self.service.c))
        f=self.form("contract","RECORD_SIGNATURE",cid)
        self.assertEqual(self.post(f,dict(signed_state="SIGNED",signed_date="",reason="Тест",attest="1"))["code"],303)
        f=self.form("contract","RECORD_PHASE",cid)
        self.assertEqual(self.post(f,dict(phase="AWAIT_EXECUTION",reason="Тест",attest="1"))["code"],303)
        self.assertIsNone(self.service.c[cid].signed_date)
        self.assertEqual(self.service.c[cid].activation_state,"NOT_REQUESTED")

    def test_manual_unknowns_preserved_without_fake_dates(self):
        f=self.form("tender","CREATE")
        v=dict(title="Ручная закупка",buyer="Тест",source="",law="UNKNOWN",reported_procedure_id="",service_kind="UNKNOWN",lot_id="",source_url="",reported_eis_url="",reported_etp_url="",nmc="",notes="",complaint_status="Жалоба неизвестна")
        self.assertEqual(self.post(f,v)["code"],303);rid=next(iter(self.service.t))
        f=self.form("tender","RECORD_SUBMITTED",rid)
        self.assertEqual(self.post(f,dict(offer="",submitted_date="",reason="Факт владельца",attest="1"))["code"],303)
        row=self.service.t[rid];self.assertTrue(row.submitted);self.assertIsNone(row.submitted_date);self.assertIsNone(row.offer_kopecks)
        f=self.form("tender","RECORD_OUTCOME",rid)
        self.assertEqual(self.post(f,dict(outcome="SECOND_PLACE",outcome_date="",award="",reason="Тест",attest="1"))["code"],303)
        self.assertIsNone(self.service.t[rid].outcome_date);self.assertEqual(self.service.t[rid].outcome,"SECOND_PLACE")
