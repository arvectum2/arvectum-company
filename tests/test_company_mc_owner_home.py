import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from tools.company_mc_owner_home import render_amc_home
from tests.test_company_mc_owner_sources_view import fixture,build,T


class OwnerHomeTests(unittest.TestCase):
    def page(self,url=None,**kwargs):
        return render_amc_home(build(*fixture()),url,now=T,**kwargs)

    def test_main_company_and_child_awm_link(self):
        url="https://host.tail123.ts.net:9445/"
        view=self.page(url)
        self.assertIn("Arvectum Mission Control",view)
        for anchor in ("amc-project-sources","awm","arvectum-tenders","sionika-tenders"):
            self.assertEqual(view.count('id="'+anchor+'"'),1)
            if anchor!="awm":self.assertIn('href="#'+anchor+'"',view)
        self.assertIn('href="'+url+'"',view)
        nav=view.split('<nav aria-label="Разделы кабинета"',1)[1].split("</nav>",1)[0]
        self.assertIn('href="'+url+'">AWM ↗',nav)
        self.assertIn('href="/">AMC',nav)
        self.assertIn('href="#amc-home">↑ Наверх',nav)
        self.assertIn('DTR · Арвектум',nav)
        self.assertIn('</header><nav',view)
        self.assertIn('position:sticky',view)
        self.assertIn("автоматически пока не обновляется",view)
        self.assertIn("Это не время обновления источников",view)
        self.assertEqual(view.count("Текущая подборка не подтверждена."),2)
        self.assertNotIn("<script",view)
        self.assertNotIn("data-card=\"awm\"",view)

    def test_awm_url_not_verified_is_not_an_external_link(self):
        html=self.page()
        self.assertIn("Доступ к панели AWM пока не подтверждён",html)
        self.assertNotIn('href="https://',html)
        for url in ("http://host.tail123.ts.net/","https://host.example.com/",
                    "javascript:alert(1)","https://a.ts.net@evil.test/",
                    "https://a.ts.net/?redirect=evil","https://a.ts.net/#evil",
                    "https://a.ts.net/path","https://a.ts.net:99999/",
                    "https://A.ts.net/","https://a.ts.net/\n",15):
            with self.subTest(url=url),self.assertRaises(ValueError):
                self.page(url)

    def test_trusted_tender_contract_not_arbitrary_html(self):
        got=[]
        def render(**kwargs):
            got.append(kwargs)
            return '<section id="arvectum-tenders">checked</section><section id="sionika-tenders">checked</section>'
        with patch.dict(sys.modules,{"tools.company_mc_owner_tenders_view":SimpleNamespace(render_tender_sections=render)}):
            html=self.page(tender_inputs={"dtr_receipt":{"test":True},"soap_scope":None})
            self.assertIn('id="arvectum-tenders">checked',html)
            self.assertEqual(got,[{"dtr_receipt":{"test":True},"soap_scope":None,"now":T}])
            for bad in ("<script/>",{"html":"<script/>"},{"now":T}):
                with self.assertRaises(ValueError):self.page(tender_inputs=bad)

    def test_summary_not_present_when_project_snapshot_invalid(self):
        data=build(*fixture())
        data["projects"]=24
        with self.assertRaises(ValueError):
            render_amc_home(data,now=T)

    def test_aware_clock_required(self):
        with self.assertRaises(ValueError):
            render_amc_home(build(*fixture()),now=T.replace(tzinfo=None))


    def test_main_projects_collapsed_by_default_with_all_rows_available(self):
        from tests.test_company_mc_owner_sources_view import fixture,build,T
        from tools.company_mc_owner_home import render_amc_home
        h=render_amc_home(build(*fixture()),now=T)
        self.assertIn('<details><summary>AMC',h)
        self.assertNotIn('<details open>',h)
        self.assertEqual(h.count('<th scope="row">'),23)

if __name__=="__main__":
    unittest.main()
