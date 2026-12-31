"""AMC search UI over synthetic, scripted read port; no live data/provider."""
import hashlib,http.client,threading,unittest
from dataclasses import replace
from datetime import datetime,timezone
from decimal import Decimal
from http.server import HTTPServer
from urllib.parse import urlencode
from unittest.mock import patch
from tools import company_mc_owner_server as server
from tools import company_mc_procurement_search as s
from tools.company_mc_owner_registry_bridge import OwnerBinding
from tests.test_company_mc_owner_registry import FixtureService

LOGIN="owner@fixture.invalid"; HOST="owner.fixture.ts.net:9446"
CFG={"host":HOST,"owner_login_sha256":hashlib.sha256(LOGIN.encode()).hexdigest()}
BIND=OwnerBinding("arvectum","fixture-actor",CFG["owner_login_sha256"],"Арвектум (fixture)")
CAT=s.SearchCatalog(("44fz","223fz","commercial","UNKNOWN"),("Аукцион","Котировки"),("Регион А","Регион Б"),("fixture","other"),("EUR","RUB"))
ROW=s.CatalogRow("00000000-0000-0000-0000-000000000001","fixture","n-1","fixture-1","Сайт <script>x</script>","44fz",
                 "Аукцион","Регион А","Заказчик А","1234567890",Decimal("36000.25"),"RUB",
                 datetime(2027,1,1,0,0,tzinfo=timezone.utc),())
def facets(rows):
    out={k:{} for k in ("law","purchase_method","region","source","currency")}
    for r in rows:
        for k,v in out.items():
            label=getattr(r,k)
            if label is not None and label!="UNKNOWN":v[label]=v.get(label,0)+1
    return out
def page(q,rows=(ROW,),*,missing=1,binding=BIND):
    n=len(rows)
    return s.CatalogPage(binding,q,rows,n+missing,n,missing,n,
        "PARTIAL_ADMITTED_PROJECTION" if missing else "FINITE_ADMITTED_PROJECTION","UNKNOWN",
        {k:sum(k in r.unknown_fields for r in rows) for k in s.UNKNOWN},facets(rows),
        q.offset,q.limit,False)
class Port:
    binding=BIND
    def __init__(self):self.calls=[]; self.catalog_calls=0;self.result=lambda q:page(q)
    def catalog(self):self.catalog_calls+=1;return CAT
    def search(self,q):self.calls.append(q);return self.result(q)

class Cases(unittest.TestCase):
    def setUp(self):
        self.port=Port();self.registry=FixtureService();self.registry.binding=BIND
        handler=server.handler_for(CFG,self.registry,procurement_search_service=self.port)
        self.http=HTTPServer(("127.0.0.1",0),handler)
        self.thread=threading.Thread(target=self.http.serve_forever,kwargs={"poll_interval":.01},daemon=True);self.thread.start()
        self.addCleanup(self.http.server_close);self.addCleanup(self.thread.join,2);self.addCleanup(self.http.shutdown)
    def req(self,path=s.PATH,method="GET",auth=True,host=HOST):
        h={"Host":host}
        if auth:h["Tailscale-User-Login"]=LOGIN
        c=http.client.HTTPConnection("127.0.0.1",self.http.server_port,timeout=3)
        try:
            c.request(method,path,headers=h)
            r=c.getresponse();return r.status,dict(r.getheaders()),r.read().decode()
        finally:c.close()
    def test_auth_before_port(self):
        self.assertEqual(self.req(auth=False)[0],403)
        self.assertEqual(self.req(host="wrong")[0],403)
        self.assertEqual(self.port.calls,[]);self.assertEqual(self.port.catalog_calls,0)
    def test_head_and_mutation_never_query(self):
        self.assertEqual(self.req(method="HEAD")[0],200)
        for method in ("POST","PUT","PATCH","DELETE"):self.assertEqual(self.req(method=method)[0],405)
        self.assertEqual(self.port.calls,[]);self.assertEqual(self.port.catalog_calls,0)
        self.assertEqual(self.registry.calls,[])
    def test_typed_combined_query_and_returned_rows_only(self):
        raw=urlencode([("text","другой текст"),("buyer","Заказчик"),("laws","44fz"),("laws","223fz"),
             ("purchase_methods","Аукцион"),("regions","Регион А"),("source","fixture"),("buyer_inn","1234567890"),
             ("currency","RUB"),("price_from","1000,05"),("price_to","50000"),("deadline_from","2027-01-01"),("deadline_to","2027-01-02")])
        code,headers,body=self.req(s.PATH+"?"+raw)
        self.assertEqual(code,200);self.assertEqual(len(self.port.calls),1)
        q=self.port.calls[0]
        self.assertEqual(q.laws,("44fz","223fz"));self.assertEqual(q.purchase_methods,("Аукцион",))
        self.assertEqual(q.price_from,Decimal("1000.05"));self.assertEqual(q.price_to,Decimal("50000"))
        self.assertEqual(q.deadline_from,datetime(2026,12,31,21,0,tzinfo=timezone.utc))
        self.assertEqual(q.deadline_to,datetime(2027,1,2,20,59,59,999999,tzinfo=timezone.utc))
        self.assertEqual(q.text,"другой текст")  # deliberately non-matching fixture: AMC never re-filters
        self.assertIn("Сайт &lt;script&gt;x&lt;/script&gt;",body);self.assertNotIn("<script>x</script>",body)
        self.assertIn("36000.25 RUB",body);self.assertIn("Охват рынка неизвестен",body)
        self.assertIn("Статус не подтверждён",body);self.assertIn("Ссылка пока не выдаётся",body)
        self.assertIn('name="laws" value="44fz" checked',body);self.assertIn("Активные фильтры",body)
        self.assertIn("Мои закупки",body);self.assertIn("no-store",headers["Cache-Control"])
        self.assertIn("script-src 'none'",headers["Content-Security-Policy"])
        self.assertEqual(s.parse_query(urlencode(s.params(q)),CAT),q)
        self.assertEqual(self.registry.calls,[])
    def test_source_currency_suggestions_and_exact_selection(self):
        code,_,body=self.req(s.PATH+"?source=fixture&currency=RUB")
        self.assertEqual(code,200)
        self.assertIn('name="source" type="text" value="fixture" list="source-choices"',body)
        self.assertIn('name="currency" type="text" value="RUB" list="currency-choices"',body)
        self.assertIn('<option value="fixture" label="fixture (совпадений сейчас: 1)">',body)
        self.assertIn('<option value="other" label="other">',body)
        self.assertIn('<option value="RUB" label="RUB (совпадений сейчас: 1)">',body)
        self.assertIn('<option value="EUR" label="EUR">',body)
        self.assertIn("Тип региона (заказчик или место поставки) не подтверждён",body)
        self.assertIn("Статус не подтверждён",body)
        self.assertEqual(self.port.calls[0].source,"fixture")
        self.assertEqual(self.port.calls[0].currency,"RUB")
        self.assertNotIn("sources",s.query_payload(self.port.calls[0]))
        self.assertNotIn("currencies",s.query_payload(self.port.calls[0]))
        self.assertEqual(self.registry.calls,[])

    def test_suggestions_escape_native_values_and_are_bounded(self):
        dangerous='X"><script>alert(1)</script>'
        catalog=s.SearchCatalog(sources=(dangerous,"bad  spacing","fixture"),currencies=("RUB",))
        self.port.catalog=lambda:catalog
        status,_,body=self.req()
        self.assertEqual(status,200)
        self.assertIn('X&quot;&gt;&lt;script&gt;alert(1)&lt;/script&gt;',body)
        self.assertNotIn("<script>alert(1)</script>",body)
        self.assertNotIn("bad  spacing",body)
        self.port.catalog=lambda:s.SearchCatalog(sources=tuple(f"s{i:03}" for i in range(101)))
        status,_,body=self.req()
        self.assertEqual(status,200)
        self.assertIn("Показаны первые 100 вариантов",body)
        self.assertNotIn('<option value="s100"',body)
        for sources,currencies in ((("a","A"),()),((),("rub",)),((),("RUB","RUB"))):
            with self.assertRaises(ValueError):
                s.SearchCatalog(sources=sources,currencies=currencies)

    def test_reject_invalid_query_without_search(self):
        for raw in ("org=sionika","status=OPEN","text=a&text=b","laws=44fz&laws=44fz","laws=bad",
                    "price_from=10","currency=RUB&price_from=20&price_to=10","deadline_from=2027-02-30",
                    "unknown_fields=law&laws=44fz","unknown_fields=price&currency=RUB&price_from=1",
                    "offset=5001","buyer_inn=%00","text=%FF","text=%QQ"):
            with self.subTest(raw=raw):self.assertEqual(self.req(s.PATH+"?"+raw)[0],400)
        self.assertEqual(self.port.calls,[])
    def test_empty_partial_not_market_absence(self):
        self.port.result=lambda q:page(q,(),missing=7)
        code,_,body=self.req()
        self.assertEqual(code,200);self.assertIn("прочитано 0 из 7",body)
        self.assertIn("Совпадений среди прочитанных допущенных записей: 0",body)
        self.assertIn("Это не означает отсутствие закупок на рынке",body)
    def test_unknown_filter_passed_as_explicit_and(self):
        raw=urlencode([("unknown_fields","purchase_method"),("unknown_fields","deadline")])
        self.port.result=lambda q:page(q,(),missing=2)
        self.assertEqual(self.req(s.PATH+"?"+raw)[0],200)
        self.assertEqual(self.port.calls[0].unknown_fields,("purchase_method","deadline"))
    def test_foreign_or_mismatched_echo_fails(self):
        self.port.result=lambda q:page(q,binding=replace(BIND,organization_id="sionika"))
        self.assertEqual(self.req()[0],503)
        self.port.result=lambda q:page(replace(q,text="foreign"))
        self.assertEqual(self.req()[0],503)
    def test_unavailable_and_existing_routes_preserved(self):
        with patch.object(server,"read_owner_body",return_value=b"<main>existing owner</main>"):
            self.assertIn("Поиск закупок",self.req("/")[2])
        code,_,body=self.req("/registry")
        self.assertEqual(code,200);self.assertIn("Поиск закупок",body);self.assertIn("Мои заявки",body)
        self.assertEqual(self.port.calls,[]);self.assertEqual(self.registry.calls,[])
        with self.assertRaises(ValueError):server.handler_for(CFG,self.registry,procurement_search_service=type("P",(),{"binding":replace(BIND,organization_id="sionika")})())
    def test_malformed_producer_counts_fail_closed(self):
        def malformed(q):
            p=page(q);p.facets["law"]["44fz"]=2;return p
        self.port.result=malformed
        self.assertEqual(self.req()[0],503)
    def test_contradictory_producer_visible_page_fails_http503(self):
        def wrong_law(q):
            p=page(q);p.facets["law"]={"223fz":1};return p
        def wrong_buyer(q):
            p=page(q);p.unknown_counts["buyer"]=1;return p
        def wrong_native_label(q):
            p=page(q);p.facets["purchase_method"]={"аукцион":1};return p
        def duplicate_fold(q):
            p=page(q);p.facets["region"]={"Регион А":1,"регион а":0};return p
        def wrong_representative(q):
            p=page(q);p.facets["region"]={"РЕГИОН А":1};return p
        for result in (wrong_law,wrong_buyer,wrong_native_label,duplicate_fold,wrong_representative):
            with self.subTest(result=result.__name__):
                self.port.result=result
                self.assertEqual(self.req()[0],503)
    def test_partial_page_counts_require_only_visible_witness(self):
        rows=tuple(replace(ROW,id=f"00000000-0000-0000-0000-{i:012d}") for i in range(1,51))
        def partial(q):
            f=facets(rows+(ROW,))
            # One unseen row may use a lexically smaller display alias, or
            # supply UNKNOWN buyer; neither can be inferred from current page.
            f["region"]={"РЕГИОН А":51}
            counts={k:int(k=="buyer") for k in s.UNKNOWN}
            return s.CatalogPage(BIND,q,rows,52,51,1,51,"PARTIAL_ADMITTED_PROJECTION","UNKNOWN",
                counts,f,q.offset,q.limit,True)
        self.port.result=partial
        self.assertEqual(self.req()[0],200)
        def impossible_buyer(q):
            p=partial(q);p.unknown_counts["buyer"]=2;return p
        def impossible_label(q):
            p=partial(q);p.facets["law"]={"44fz":49,"223fz":2};return p
        def split_fold(q):
            p=partial(q);p.facets["region"]={"РЕГИОН А":50,"Регион А":1};return p
        for result in (impossible_buyer,impossible_label,split_fold):
            with self.subTest(result=result.__name__):
                self.port.result=result
                self.assertEqual(self.req()[0],503)
    def test_complete_page_native_casefold_representative(self):
        r=replace(ROW,id="00000000-0000-0000-0000-000000000002",region="РЕГИОН А")
        def complete(q):
            f=facets((ROW,r));f["region"]={"РЕГИОН А":2}
            return s.CatalogPage(BIND,q,(ROW,r),2,2,0,2,"FINITE_ADMITTED_PROJECTION","UNKNOWN",
                {k:0 for k in s.UNKNOWN},f,q.offset,q.limit,False)
        self.port.result=complete
        self.assertEqual(self.req()[0],200)
        def wrong(q):
            p=complete(q);p.facets["region"]={"Регион А":2};return p
        self.port.result=wrong
        self.assertEqual(self.req()[0],503)
    def test_page_invariants(self):
        q=s.CatalogQuery()
        with self.assertRaises(ValueError):replace(page(q),market_coverage="COMPLETE")
        with self.assertRaises(ValueError):replace(page(q),rows=(ROW,ROW),matched_count=2,read_count=2,scope_count=3)
        with self.assertRaises(ValueError):replace(page(q),scope_count=7)
        with self.assertRaises(ValueError):replace(ROW,price=Decimal("NaN"))
    def test_offset_link_preserves_filters_and_limit(self):
        rows=tuple(replace(ROW,id=f"00000000-0000-0000-0000-{i:012d}") for i in range(1,51))
        self.port.result=lambda q:s.CatalogPage(BIND,q,rows,52,51,1,51,"PARTIAL_ADMITTED_PROJECTION","UNKNOWN",
            {k:0 for k in s.UNKNOWN},facets(rows+(ROW,)),q.offset,q.limit,True)
        code,_,body=self.req(s.PATH+"?text=site")
        self.assertEqual(code,200);self.assertIn("text=site&amp;offset=50",body)
    def test_default_without_read_port(self):
        import io
        from email.message import Message
        h=object.__new__(server.handler_for(CFG));h.path=s.PATH;h.command="GET";h.wfile=io.BytesIO()
        h.headers=Message();h.headers["Host"]=HOST;h.headers["Tailscale-User-Login"]=LOGIN
        status={};h.send_response=lambda n:status.update(code=n);h.send_header=lambda *a:None;h.end_headers=lambda:None
        h.do_GET();self.assertEqual(status["code"],503);self.assertIn("не подключён",h.wfile.getvalue().decode())
    def test_exact_wire_conversion_and_unsupported_source_fields(self):
        from dataclasses import asdict
        q=s.parse_query("laws=44fz&currency=rub&price_from=10.13&deadline_from=2027-01-01",CAT)
        payload=s.query_payload(q)
        self.assertEqual(payload["laws"],["44fz"]);self.assertEqual(payload["currency"],"RUB")
        self.assertEqual(payload["price_from"],"10.13");self.assertEqual(payload["deadline_from"],"2026-12-31T21:00:00+00:00")
        self.assertNotIn("organization_id",payload)
        wire=asdict(page(q));wire.pop("binding");wire.pop("query");wire["rows"]=[asdict(ROW)]
        wire["rows"][0].update(price="36000.25",deadline="2027-01-01T00:00:00Z",unknown_fields=[])
        self.assertEqual(s.page_from_wire(wire,BIND,q),page(q))
        wire["rows"][0]["official_url"]="https://example.invalid"
        with self.assertRaises(ValueError):s.page_from_wire(wire,BIND,q)
    def test_unknown_distinct_from_zero_and_currency(self):
        q=s.CatalogQuery()
        r=replace(ROW,price=Decimal("0"),currency=None,deadline=None,unknown_fields=("currency","deadline"))
        self.port.result=lambda q:page(q,(r,))
        code,_,body=self.req();self.assertEqual(code,200);self.assertIn('0 <span class="muted">Не установлено</span>',body)
        self.assertIn("Срок не установлен",body)
        self.assertNotIn("0 RUB",body)
