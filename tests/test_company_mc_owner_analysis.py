"""Synthetic owner analysis UI; no live data or backend configuration."""
import hashlib,io,unittest
from datetime import datetime,timezone
from dataclasses import replace
from email.message import Message
from urllib.parse import urlencode,urlsplit
from unittest.mock import Mock
from tools import company_mc_owner_analysis as A
from tools import company_mc_owner_registry as R
from tools import company_mc_owner_server as S
from tools.company_mc_owner_registry_bridge import OwnerBinding
from test_company_mc_owner_registry import FixtureService,Forms

NOW=datetime.now(timezone.utc)
FIELDS=(A.FieldSpec("hosting.responsibility","Хостинг","Хостинг","ENUM",True,options=(("CUSTOMER","Заказчик"),("CONTRACTOR","Исполнитель"))),
 A.FieldSpec("delivery.mode","Выезд","Место","ENUM",True,options=(("REMOTE","Дистанционно"),("ONSITE","Очно"))),
 A.FieldSpec("delivery.region","Регион исполнения","Место","TEXT",True,operators=("state","eq","contains","in")),
 A.FieldSpec("domain.required","Домен","Домен","BOOLEAN",True),
 A.FieldSpec("economics.nmc","НМЦ","Экономика","MONEY",False,operators=("state","eq","between")),
 A.FieldSpec("cost_item.amount","Сумма","Позиции расходов","MONEY",True,True),
 A.FieldSpec("cost_item.name","Статья","Позиции расходов","TEXT",True,True),
 A.FieldSpec("cost_item.category","Категория","Позиции расходов","ENUM",True,True,options=(("HOSTING","Хостинг"),)),
 A.FieldSpec("cost_item.responsibility","Кто платит","Позиции расходов","ENUM",True,True,options=(("CONTRACTOR","Исполнитель"),)))
def card():
    o=A.Observation("KNOWN",False,"DECLARED",NOW.isoformat(),None,(A.Evidence("Проверка",None,"<script>не код</script>"),),verification="VERIFIED",review_required=False)
    u=A.Observation("UNKNOWN")
    return A.AnalysisCard("fixture-1","Тест <script>","Заказчик",0,(A.FieldValue("domain.required",None,(o,),None,o),A.FieldValue("delivery.region",None,(),None,u)),True)
class FixtureAnalysis:
    def __init__(self):self.calls=[];self.reads=0
    def catalog(self):return FIELDS
    def search(self,q):self.reads+=1;return A.AnalysisPage("Demo", (card(),),1,q.after_deal_id,synthetic=True)
    def get(self,d):self.reads+=1;return card()
    def execute(self,c):self.calls.append(c);return A.AnalysisResult(c.deal_id,1)
class AnalysisTests(unittest.TestCase):
    def test_filters_typed_and_roundtrip(self):
        q=A.parse_query("quick.hosting.responsibility=CONTRACTOR&quick.delivery.mode=REMOTE&quick.delivery.region=Москва&field0=domain.required&op0=eq&value0=false&field1=economics.nmc&op1=between&value1=100%3B200",FIELDS)
        self.assertEqual(len(q.predicates),5);self.assertIs(q.predicates[3].value,False)
        self.assertEqual(q.predicates[4].value,({"minor":10000,"currency":"RUB"},{"minor":20000,"currency":"RUB"}))
        self.assertEqual(A.parse_query(urlsplit(A.query_url(q)).query,FIELDS),q)
        payer=A.parse_query("quick.hosting_payer=CONTRACTOR",FIELDS)
        self.assertEqual([(p.field_id,p.value) for p in payer.predicates],[("cost_item.category","HOSTING"),("cost_item.responsibility","CONTRACTOR")])
        self.assertEqual(A.parse_query(urlsplit(A.query_url(payer)).query,FIELDS),payer)
        for raw in ("field0=domain.required&op0=eq&value0=UNKNOWN","field0=domain.required&op0=state&value0=NO","deal_id=fixture-1&column=delivery.mode"):
            with self.assertRaises(R.FormError):A.parse_query(raw,FIELDS)
    def test_full_cohort_sort_roundtrip_and_invalid_shapes(self):
        q=A.parse_query("sort_field=economics.nmc&sort_direction=desc&sort_currency=RUB&quick.delivery.mode=REMOTE",FIELDS)
        self.assertEqual((q.sort_field_id,q.sort_descending,q.sort_currency),("economics.nmc",True,"RUB"))
        self.assertEqual(A.parse_query(urlsplit(A.query_url(q)).query,FIELDS),q)
        q2=A.parse_query(urlsplit(A.query_url(q,"fixture-1")).query,FIELDS)
        self.assertEqual(q2,replace(q,after_deal_id="fixture-1"))
        for invalid in ("sort_field=economics.nmc","sort_field=delivery.mode&sort_currency=RUB",
                        "sort_field=cost_item.amount&sort_currency=RUB","sort_direction=desc",
                        "sort_field=delivery.mode&sort_unit=WORKING"):
            with self.assertRaises(R.FormError):A.parse_query(invalid,FIELDS)
        page=A.AnalysisPage("Demo",(card(),),1,None,synthetic=True)
        h=A.render_page(page,q,FIELDS)
        self.assertIn("Сортировка всей отфильтрованной выборки",h)
        self.assertIn('name="sort_field"',h);self.assertIn('name="sort_currency"',h)
        self.assertIn('href="/registry#tender-fixture-1"',A.render_card(card(),FIELDS,b"x"*32,NOW))
    def test_display_source_not_false_unknown(self):
        h=A.render_card(card(),FIELDS,b"x"*32,NOW)
        self.assertIn("ДЕМОНСТРАЦИЯ",h);self.assertIn("Нет",h);self.assertIn("Не установлено",h);self.assertIn("Источник / утверждение",h)
        self.assertIn("&lt;script&gt;",h);self.assertNotIn("<script>",h)
        self.assertIn("Добавить позицию",h);self.assertIn("manual:",h)
        forms=Forms(h.encode()).forms
        self.assertFalse(any(x.get("field_id")=="economics.nmc" for x in forms))
        archive=A.render_card(replace(card(),archived=True),FIELDS,b"x"*32,NOW)
        self.assertIn("Архивная закупка",archive);self.assertEqual(Forms(archive.encode()).forms,[])
    def test_unverified_known_not_green(self):
        s=FIELDS[3];o=A.Observation("KNOWN",True,"INFERRED",verification="UNVERIFIED",review_required=True)
        self.assertIn("tag-review",A.cell(s,o));self.assertNotIn("tag-known",A.cell(s,o))
        o=A.Observation("KNOWN",True,"OWNER",verification="UNVERIFIED",review_required=False);self.assertIn("tag-owner",A.cell(s,o))
        o=A.Observation("KNOWN",True,"DECLARED",verification="VERIFIED",review_required=False);self.assertIn("tag-known",A.cell(s,o))
    def test_auth_and_csrf(self):
        a=FixtureAnalysis();r=FixtureService();host="owner.test.ts.net:9446";login="owner@test.invalid"
        cfg={"host":host,"owner_login_sha256":hashlib.sha256(login.encode()).hexdigest()};a.binding=r.binding=OwnerBinding("arvectum","fixture",cfg["owner_login_sha256"],"Demo");handler=S.handler_for(cfg,r,a)
        def req(method,path,body=None,auth=True,origin=True,klass=None):
            h=object.__new__(klass or handler);h.path=path;h.command=method;h.wfile=io.BytesIO();h.rfile=io.BytesIO(body or b"");h.connection=Mock();h.headers=Message();h.headers["Host"]=host
            if auth:h.headers["Tailscale-User-Login"]=login
            if origin:h.headers["Origin"]="https://"+host
            if body is not None:h.headers["Content-Type"]="application/x-www-form-urlencoded";h.headers["Content-Length"]=str(len(body))
            out={};h.send_response=lambda c:out.update(code=c);h.send_header=lambda k,v:out.update({k:v});h.end_headers=lambda:None
            getattr(h,"do_"+method)();return out,h.wfile.getvalue()
        self.assertEqual(req("GET",A.PATH,auth=False)[0]["code"],403);self.assertEqual(a.reads,0)
        self.assertEqual(req("GET",A.PATH,klass=S.handler_for(cfg,r))[0]["code"],404)
        h,b=req("GET",A.PATH+"?deal_id=fixture-1");self.assertEqual(h["code"],200);self.assertEqual(h["Cache-Control"],"no-store")
        f=next(x for x in Forms(b).forms if x.get("field_id")=="domain.required")
        data=f|{"state":"KNOWN","value":"false","reason":"тест"}
        self.assertEqual(req("POST",A.PATH,urlencode(data).encode(),origin=False)[0]["code"],403)
        self.assertEqual(req("POST",A.PATH,urlencode(data|{"field_id":"economics.nmc"}).encode())[0]["code"],400)
        self.assertEqual(req("POST",A.PATH,urlencode(data|{"state":"CONFLICT","value":""}).encode())[0]["code"],400)
        h,_=req("POST",A.PATH,urlencode(data).encode());self.assertEqual(h["code"],303);self.assertEqual(len(a.calls),1);self.assertIs(a.calls[0].value,False)
        self.assertEqual(r.calls,[])
        a.binding=OwnerBinding("sionika","fixture",cfg["owner_login_sha256"],"Demo")
        with self.assertRaises(ValueError):S.handler_for(cfg,r,a)
if __name__=="__main__":unittest.main()
