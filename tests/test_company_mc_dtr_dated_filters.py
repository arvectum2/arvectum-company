"""Filter only the current confirmed archived DTR table, no provider or DB."""
from datetime import timedelta
from email.message import Message
import io
import re
import unittest
from unittest.mock import patch

from tools import company_mc_owner_server as server
from tools.company_mc_owner_tenders_view import parse_dtr_filter,render_tender_sections
from tests.test_company_mc_dtr_active_shortlist import T,OBS,row,wire,parse
from tests.test_company_mc_procurement_search import CFG,HOST,LOGIN


def card(n,**kw):
    number=str(n)*19
    return row(registry_number=number,official_url="https://zakupki.gov.ru/epz/order/notice/ea20/view/common-info.html?regNumber="+number,**kw)


def fixture():
    rows=[card(0,title="Сопровождение сайта",price_rub="60000.00"),
          card(1,title="Вторая услуга",price_rub="120000.00"),
          card(2,title="Неизвестная цена",price_rub=None,state="NEEDS_REVIEW",review_reasons=["PRICE_UNCONFIRMED"]),
          card(3,title="Истёкшая услуга",deadline_utc=(OBS+timedelta(seconds=30)).isoformat())]
    r,b=wire(rows)
    return parse(r,b)


def visible(html):
    # Only current actual table rows, not collapsed summary or previous archive.
    html=html.split('<summary>Предыдущий архивный срез',1)[0].split('id="sionika-tenders"',1)[0]
    return [r for r in re.findall(r'<tr role="row">.*?</tr>',html,re.S) if 'role="rowheader"' in r]


class Cases(unittest.TestCase):
    def test_match_price_law_title_number_and_expiration(self):
        archive=fixture()
        def render(raw):
            return render_tender_sections(dtr_active_export=archive,dtr_filters=parse_dtr_filter(raw),now=T)
        unfiltered=render("")
        self.assertEqual(len(visible(unfiltered)),3);self.assertIn("Показано 3 из 3",unfiltered)
        for raw,expected in (("dtr_q=СОПРОВОЖДЕНИЕ",1),("dtr_q="+str(1)*19,1),
                             ("dtr_law=44fz&dtr_max_price=60000,00",1),("dtr_law=223fz",0),
                             ("dtr_max_price=59999.99",0),("dtr_q=Неизвестная",1),
                             ("dtr_q=Неизвестная&dtr_max_price=2000000",0)):
            with self.subTest(raw=raw):
                h=render(raw)
                self.assertEqual(len(visible(h)),expected)
                self.assertIn(f"Показано {expected} из 3",h)
                self.assertIn("Только эта выгрузка, не весь рынок",h)
        self.assertNotIn("Истёкшая услуга",unfiltered)

    def test_finite_current_only_previous_and_sionika_unchanged(self):
        archive=fixture()
        finite={"state":"DATED_ONLY","observed_at_utc":OBS.isoformat(),
                "coverage":{"verified":2,"pending":2,"missing":12,"documents":1253},"archive":archive}
        a=render_tender_sections(dtr_finite=finite,dtr_active_export=archive,now=T)
        b=render_tender_sections(dtr_finite=finite,dtr_active_export=archive,dtr_filters=parse_dtr_filter("dtr_max_price=60000"),now=T)
        self.assertEqual(len(visible(a)),3);self.assertEqual(len(visible(b)),1)
        self.assertEqual(a.split('<summary>Предыдущий архивный срез',1)[1],b.split('<summary>Предыдущий архивный срез',1)[1])
        self.assertEqual(a.count('name="dtr_q"'),1);self.assertEqual(b.count('name="dtr_q"'),1)
        self.assertIn('data-amc-finite-observation="dated"',b)
        unknown=render_tender_sections(dtr_finite={"state":"UNAVAILABLE"},dtr_filters=parse_dtr_filter("dtr_max_price=60000"),now=T)
        self.assertNotIn("Показано 0 из 0",unknown);self.assertNotIn('name="dtr_q"',unknown)

    def test_invalid_queries_and_escaping(self):
        for raw in ("org=sionika","dtr_q=a&dtr_q=b","dtr_law=bad","dtr_max_price=-1","dtr_max_price=NaN",
                    "dtr_q=%FF","dtr_q=%00","dtr_q=%QQ","dtr_max_price=1.001","dtr_q="+"a"*181):
            with self.subTest(raw=raw),self.assertRaises(ValueError):parse_dtr_filter(raw)
        h=render_tender_sections(dtr_active_export=fixture(),dtr_filters=parse_dtr_filter("dtr_q=%22%3Cscript%3E"),now=T)
        self.assertIn("&quot;&lt;script&gt;",h);self.assertNotIn("<script>",h)

    def test_http_route_owner_only_bounded_and_scriptless(self):
        handler=server.handler_for(CFG)
        calls=[]
        def body(config,now,*,dtr_filters=None):
            calls.append(dtr_filters)
            return render_tender_sections(dtr_active_export=fixture(),dtr_filters=dtr_filters,now=T).encode()
        def req(path,auth=True,method="GET"):
            h=object.__new__(handler);h.path=path;h.command=method;h.headers=Message();h.headers["Host"]=HOST
            if auth:h.headers["Tailscale-User-Login"]=LOGIN
            h.wfile=io.BytesIO();status={};headers={}
            h.send_response=lambda code:status.update(code=code)
            h.send_header=lambda k,v:headers.update({k:v});h.end_headers=lambda:None
            getattr(h,"do_"+method)()
            return status["code"],headers,h.wfile.getvalue().decode()
        with patch.object(server,"read_owner_body",side_effect=body):
            self.assertEqual(req("/?dtr_q=x",False)[0],403)
            self.assertEqual(req("/?org=sionika")[0],400)
            self.assertEqual(req("/?dtr_q=x",method="POST")[0],405)
            self.assertEqual(calls,[])
            self.assertEqual(req("/?dtr_q=x",method="HEAD")[0],200)
            self.assertEqual(calls,[])
            code,headers,html=req("/?dtr_max_price=60000")
        self.assertEqual(code,200);self.assertIn("Показано 1 из 3",html)
        self.assertIn("form-action 'self'",headers["Content-Security-Policy"])
        self.assertIn("script-src 'none'",headers["Content-Security-Policy"])
        self.assertEqual(headers["Referrer-Policy"],"no-referrer")
        self.assertEqual(headers["Cache-Control"],"no-store")


if __name__=="__main__":unittest.main()
