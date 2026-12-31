from dataclasses import replace
from datetime import timedelta
import unittest

from tests.test_company_mc_dtr_active_shortlist import T,OBS,wire,parse,row
from tools.company_mc_tender_daily_digest import daily_digest
from tools.company_mc_owner_registry import RegistrySnapshot,TenderCard,ContractCard


def digest(**kw):
    return daily_digest(organization_id="arvectum",now=kw.pop("now",T),**kw)


def actual_shaped_fixture():
    # Unit test only, deliberately uses an actual-shaped projection.
    cards=(TenderCard("a",1,"Fixture A","Fixture",submitted=True),
           TenderCard("b",1,"Fixture B","Fixture"),
           TenderCard("c",1,"Fixture C","Fixture",decision="GO"),
           TenderCard("d",1,"Fixture D","Fixture",outcome="WON",submitted=True),
           TenderCard("e",1,"Fixture E","Fixture",archived=True,submitted=True))
    contracts=(ContractCard("c-1",1,"Fixture contract","Fixture",linked_deal_id="d",signed_state="SIGNED"),)
    return RegistrySnapshot("Fixture only",cards,contracts,False)


class DailyDigestTests(unittest.TestCase):
    def test_unknown_is_not_zero_and_no_dispatch(self):
        d=digest()
        self.assertIsNone(d["market"]["scope_counts"])
        self.assertIsNone(d["owner_registry"]["counts"])
        self.assertIn("число кандидатов и сроки неизвестны",d["preview_text"])
        self.assertIn("Не отправлено.",d["preview_text"])
        self.assertEqual(d["delivery"],{"state":"NOT_ATTEMPTED","allowed":False,"provider":None})
        for k in ("analysis_results","agent_recommendations","auction_schedule","official_new_results"):
            self.assertIsNone(d[k])
    def test_source_scope_no_market_claim(self):
        report,raw=wire()
        d=digest(dtr_active_export=parse(report,raw))
        m=d["market"]
        self.assertEqual(m["region_plan_codes"],["77","78"])
        self.assertFalse(m["current_market_complete"])
        self.assertFalse(m["official_status_verified"])
        self.assertEqual(m["scope_counts"]["archive_candidates_without_expired_known_deadline"],1)
        self.assertEqual(len(m["upcoming"]),1)
        src=parse(report,raw);src["current_market_complete"]=True
        self.assertIsNone(digest(dtr_active_export=src)["market"]["scope_counts"])
    def test_expired_and_stale(self):
        report,raw=wire([row(deadline_utc=(OBS+timedelta(days=1)).isoformat())])
        m=digest(dtr_active_export=parse(report,raw),now=T+timedelta(days=2))["market"]
        self.assertEqual(m["state"],"DATED_STALE_ARCHIVE")
        self.assertEqual(m["scope_counts"]["archive_candidates_without_expired_known_deadline"],0)
        self.assertEqual(m["upcoming"],[])
    def test_canonical_owner_flags_not_inferred(self):
        snap=actual_shaped_fixture()
        d=digest(registry_snapshot=snap,registry_observed_at=T)
        c=d["owner_registry"]["counts"]
        self.assertEqual(c["submitted_pending_outcome"],1)
        self.assertEqual(c["owner_stages"]["decision"],1)
        self.assertEqual(c["owner_stages"]["prepare"],1)
        self.assertEqual(c["owner_stages"]["contracted"],1)
        self.assertEqual(c["owner_stages"]["archived"],1)
        self.assertIsNone(d["auction_schedule"])
        self.assertIn("поданы и ожидают исхода — 1",d["preview_text"])
    def test_daily_dedupe_and_revision_are_distinct(self):
        snap=actual_shaped_fixture()
        a=digest(registry_snapshot=snap,registry_observed_at=T)
        b=digest(now=T+timedelta(seconds=10),registry_snapshot=snap,registry_observed_at=T+timedelta(seconds=9))
        self.assertEqual((a["daily_slot_id"],a["revision_sha256"]),(b["daily_slot_id"],b["revision_sha256"]))
        changed=replace(snap,tenders=(replace(snap.tenders[0],revision=2,outcome="LOST"),)+snap.tenders[1:])
        c=digest(registry_snapshot=changed,registry_observed_at=T)
        self.assertEqual(a["daily_slot_id"],c["daily_slot_id"])
        self.assertNotEqual(a["revision_sha256"],c["revision_sha256"])
        d=digest(now=T+timedelta(days=1))
        self.assertNotEqual(a["daily_slot_id"],d["daily_slot_id"])
    def test_wrong_organization_future_synthetic_duplicate_rejected(self):
        with self.assertRaises(ValueError):
            daily_digest(organization_id="sionika",now=T)
        snap=actual_shaped_fixture()
        for v,time in ((snap,T+timedelta(seconds=1)),(replace(snap,synthetic=True),T),
                      (replace(snap,tenders=snap.tenders+(snap.tenders[0],)),T)):
            with self.subTest(v=v),self.assertRaises(ValueError):
                digest(registry_snapshot=v,registry_observed_at=time)

if __name__=="__main__":unittest.main()
