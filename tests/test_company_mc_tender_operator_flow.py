"""Read-only owner workflow and scoped market overview; fixture evidence only."""
from datetime import timedelta
import unittest
from urllib.parse import urlencode

from tests.test_company_mc_dtr_active_shortlist import OBS,T,parse,row,wire
from tools import company_mc_owner_registry as R
from tools.company_mc_owner_tenders_view import render_tender_sections


def card(i,**kw):
    return R.TenderCard(i,1,"Synthetic "+i,"Synthetic buyer",**kw)


def contract(i,deal,**kw):
    return R.ContractCard(i,1,"Synthetic contract","Synthetic buyer",linked_deal_id=deal,**kw)


class OwnerStages(unittest.TestCase):
    def test_exclusive_stages_no_inferred_submission_or_contract(self):
        rows=(card("a"),card("b",decision="GO"),card("c",submitted=True),
              card("d",outcome="WON",reported_contract_state="SIGNED"),
              card("e",outcome="WON",submitted=True),
              card("f",outcome="SECOND_PLACE"),card("g",outcome="WITHDRAWN"),
              card("h",decision="DEFER"),card("i",decision="NO_GO"),
              card("j",archived=True,decision="GO"))
        cs=(contract("signed","e",signed_state="SIGNED"),
            contract("archived","d",signed_state="SIGNED",archived=True),
            contract("proposal","d",signed_state="DRAFT"))
        found=R._signed_contracts(cs)
        self.assertEqual([R.tender_stage(r,found) for r in rows],
            ["decision","prepare","awaiting","won","contracted","lost","other-result","deferred","no-go","archived"])
        h=R.render_registry(R.RegistrySnapshot("Synthetic",rows,cs,True),b"x"*32,T,
                            query=R.parse_registry_query("stage=contracted"),analysis_enabled=True)
        self.assertIn('id="tender-e"',h);self.assertNotIn('id="tender-d"',h)
        self.assertIn('href="#contract-signed"',h);self.assertIn('href="/#arvectum-tenders"',h)
        self.assertIn("Заключённые контракты · 1",h);self.assertNotIn("<script",h)
        self.assertIn("Проигранные · 1",h)
    def test_conflict_is_annotation_not_overwrite(self):
        rows=(card("x",submitted_date="2026-12-16",decision="GO"),)
        h=R.render_registry(R.RegistrySnapshot("Synthetic",rows,(),True),b"x"*32,T)
        self.assertIn("Подача: не зафиксирована",h)
        self.assertIn("Сверить запись",h);self.assertIn("Статусы не изменены.",h)
        self.assertFalse(rows[0].submitted)
    def test_query_scope_and_count_of_current_search(self):
        raw=urlencode(dict(q="buyer",sort="title",direction="desc",archive="all",stage="decision"))
        q=R.parse_registry_query(raw)
        self.assertEqual([r.deal_id for r in R.registry_tender_rows((card("a"),card("b",decision="GO")),q)],["a"])
        for raw in ("stage=foo","stage=won&stage=prepare","stage=won&organization=sionika","stage=%FF"):
            with self.subTest(raw=raw), self.assertRaises(R.FormError):
                R.parse_registry_query(raw)
        h=R.render_registry(R.RegistrySnapshot("Synthetic",(),(),True),b"x"*32,T,query=q)
        self.assertIn("В реестре по этому фильтру карточек нет. Рынок этим не проверен.",h)


class MarketDigest(unittest.TestCase):
    def test_real_sections_remain_separate_and_no_duplicate_official_links(self):
        report,raw=wire()
        src=parse(report,raw)
        html=render_tender_sections(dtr_active_export=src,now=T)
        a5=html[html.index('id="arvectum-tenders"'):html.index('id="sionika-tenders"')]
        other=html[html.index('id="sionika-tenders"'):]
        first=a5.split('<details class="amc-tender-diagnostics">')[0]
        self.assertIn("Рынок проверен не полностью",first)
        self.assertIn("44-ФЗ: 1/1",first);self.assertIn("223-ФЗ: 1/1",first)
        self.assertIn("Регионы в плане: 77, 78",first)
        self.assertIn("Предпросмотр закупочной сводки",first)
        self.assertEqual(first.count(src["rows"][0]["official_url"]),1)
        self.assertNotIn("Synthetic service",other)
        self.assertNotIn("Регионы в плане",other)
        self.assertNotIn("<details open",html)
    def test_malformed_or_missing_does_not_create_numbers(self):
        report,raw=wire()
        bad=parse(report,raw);bad["rows"][0]["title"]="<script>not-admitted</script>"
        for src in (None,bad):
            h=render_tender_sections(dtr_active_export=src,now=T)
            self.assertIn("число кандидатов и сроки неизвестны",h)
            self.assertNotIn("публикации сегодня: 0",h)
            self.assertNotIn("not-admitted",h)
    def test_staleness_and_expired_do_not_emit_due_links(self):
        report,raw=wire([row(deadline_utc=(OBS+timedelta(days=1)).isoformat())])
        src=parse(report,raw)
        html=render_tender_sections(dtr_active_export=src,now=T+timedelta(days=2))
        self.assertIn("старше суток",html)
        self.assertNotIn("Synthetic service",html)
        self.assertIn("Ближайшие сроки в этом срезе не подтверждены.",html)
        self.assertNotIn(src["rows"][0]["official_url"],html)


if __name__=="__main__":
    unittest.main()
