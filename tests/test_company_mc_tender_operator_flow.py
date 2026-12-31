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
    def test_existing_contract_link_gap_avoids_duplicate_prompt_and_safe_navigation(self):
        rows=(card("won-history",outcome="WON",submitted=True,reported_contract_state="SIGNED",
                   awm_preparation_allowed=True),
              card("won-linked",outcome="WON",submitted=True,reported_contract_state="SIGNED"),
              card("won-no-history",outcome="WON",submitted=True))
        cs=(contract("unlinked",None,signed_state="SIGNED"),
            contract("linked","won-linked",signed_state="SIGNED"),
            contract("missing","not-in-roster",signed_state="SIGNED"),
            contract("old",None,signed_state="SIGNED",archived=True))
        snap=R.RegistrySnapshot("Synthetic",rows,cs,True)
        h=R.render_registry(snap,b"x"*32,T,query=R.parse_registry_query("stage=won"))
        def article(key):
            return h.split('id="'+key+'"',1)[1].split("</article>",1)[0]
        history=article("tender-won-history")
        self.assertIn("Связь с договором не подтверждена",history)
        self.assertIn('href="#contracts"',history)
        self.assertIn("не создавайте повторный договор",history)
        self.assertNotIn("проверить, нужен ли договор",history)
        self.assertIn("проверить, нужен ли договор",article("tender-won-no-history"))
        self.assertNotIn('id="tender-won-linked"',h)
        self.assertIn('/registry#tender-won-linked',article("contract-linked"))
        self.assertNotIn('#tender-not-in-roster',article("contract-missing"))
        self.assertIn("карточка закупки в доступном реестре не найдена",article("contract-missing"))
        self.assertIn('/registry?stage=won#tenders',article("contract-unlinked"))
        self.assertIn("Для самостоятельного договора связь не требуется",article("contract-unlinked"))
        self.assertNotIn('/registry?stage=won#tenders',article("contract-old"))
        self.assertEqual(R.tender_stage(rows[0],R._signed_contracts(cs)),"won")
        self.assertEqual(R.tender_stage(rows[1],R._signed_contracts(cs)),"contracted")
        self.assertIn("Выигранные · 2",h)
        self.assertIn("Заключённые контракты · 1",h)
        self.assertEqual(cs[0].linked_deal_id,None)
        # The warning and links do not change any authorized actions/forms.
        self.assertIn('value="REQUEST_AWM_PREPARE"',history)
        self.assertNotIn('value="LINK_DEAL"',h)

    def test_canonical_link_is_not_active_signed_qualification(self):
        rows=(card("won-draft",outcome="WON",submitted=True,reported_contract_state="SIGNED",
                   handoff_contract_id="draft",awm_preparation_allowed=True),
              card("won-archive",outcome="WON",submitted=True,reported_contract_state="EXECUTION"),
              card("won-no-history-draft",outcome="WON",submitted=True),
              card("won-live",outcome="WON",submitted=True))
        cs=(contract("draft","won-draft",signed_state="DRAFT"),
            contract("arch","won-archive",signed_state="SIGNED",archived=True),
            contract("draft2","won-no-history-draft",signed_state="DRAFT"),
            contract("active","won-live",signed_state="SIGNED"))
        snap=R.RegistrySnapshot("Synthetic",rows,cs,True)
        h=R.render_registry(snap,b"x"*32,T,query=R.parse_registry_query("stage=won"))
        def article(key):return h.split('id="'+key+'"',1)[1].split("</article>",1)[0]
        for rid,cid in (("won-draft","draft"),("won-archive","arch"),("won-no-history-draft","draft2")):
            with self.subTest(rid=rid):
                a=article("tender-"+rid)
                self.assertIn("Договор связан; действующий подписанный договор не подтверждён",a)
                self.assertNotIn("Связь с договором не подтверждена.",a)
                self.assertNotIn("проверить, нужен ли договор",a)
                self.assertEqual(a.count('href="#contract-'+cid+'"'),1)
                self.assertIn('/registry#tender-'+rid,article("contract-"+cid))
        self.assertIn("(архив)",article("tender-won-archive"))
        self.assertIn('value="REQUEST_AWM_PREPARE"',article("tender-won-draft"))
        self.assertNotIn('id="tender-won-live"',h)
        self.assertEqual([R.tender_stage(r,R._signed_contracts(cs)) for r in rows],["won","won","won","contracted"])
        self.assertIn("Выигранные · 3",h);self.assertIn("Заключённые контракты · 1",h)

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
