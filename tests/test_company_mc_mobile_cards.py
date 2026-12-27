"""Responsive tender cards preserve exact values and links in one semantic table."""
import unittest
from html.parser import HTMLParser
from tools.company_mc_owner_tenders_view import _table,render_tender_sections
from tests.test_company_mc_dtr_active_shortlist import wire,parse,T

class Markup(HTMLParser):
    def __init__(self):
        super().__init__();self.fields=[];self.links=[];self.labels=0;self.tables=0;self.rows=0
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="table":self.tables+=1;assert a.get("role")=="table"
        if tag=="tr":self.rows+=1;assert a.get("role")=="row"
        if tag=="td" and "data-amc-field" in a:self.fields.append(a["data-amc-field"])
        if tag=="a":self.links.append(a.get("href"))
        if tag=="span" and a.get("class")=="amc-mobile-label":
            self.labels+=1;assert a.get("aria-hidden")=="true"

class MobileCards(unittest.TestCase):
    def test_automatic_one_row_exact_fields_and_link(self):
        report,raw=wire();archive=parse(report,raw)
        h=render_tender_sections(dtr_active_export=archive,now=T)
        parser=Markup();parser.feed(h)
        self.assertEqual(parser.fields,["buyer","price","deadline","law","link","filter"])
        self.assertEqual(parser.labels,6)
        self.assertEqual(parser.links,[archive["rows"][0]["official_url"]])
        self.assertIn("60 000.00 ₽",h);self.assertIn("Synthetic buyer",h)
        self.assertIn(".amc-mobile-label{display:none}",h)
        self.assertIn("@media(max-width:600px)",h)
        self.assertIn("td[data-amc-field=deadline]{order:1}",h)
        self.assertIn("td[data-amc-field=price]{order:2}",h)
        self.assertIn("td[data-amc-field=link]{order:3}",h)
    def test_sibur_layout_and_empty_rows_no_fake_labels(self):
        headers=("Закупка","Срок","Цена","Заказчик / источник","Ссылка","Фильтр")
        content='<tr><th scope="row">Example</th><td>Deadline</td><td>Price</td><td>Buyer</td><td>Link</td><td>Filter</td></tr>'
        parser=Markup();parser.feed(_table(headers,content))
        self.assertEqual(parser.fields,["deadline","price","buyer","link","filter"])
        self.assertEqual(parser.labels,5)
        parser=Markup();parser.feed(_table(headers,'<tr><td colspan="6">Unknown</td></tr>'))
        self.assertEqual(parser.fields,[]);self.assertEqual(parser.labels,0)
        self.assertEqual(parser.links,[])
        self.assertEqual(parser.rows,2)

if __name__=="__main__":unittest.main()
