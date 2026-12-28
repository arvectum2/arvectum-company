"""Synthetic opt-in phase2 placement/result; canonical registry and no AWM effect."""
from dataclasses import replace
from datetime import datetime,timezone
from urllib.parse import urlencode
import unittest
from tools import company_mc_owner_registry as R
from tools import company_mc_owner_analysis as A
from tools.company_mc_owner_registry_bridge import tender_payload
from tools.company_mc_owner_result_evidence import normalize,evidence

NOW=datetime(2026,12,28,10,tzinfo=timezone.utc)
SECRET=b'x'*32
OWNER='a'*64
class Phase2Result(unittest.TestCase):
    def cmd(self,action,**fields):
        form=R.issue(SECRET,"tender",action,"fixture-deal",2,NOW)
        return R.parse_command(urlencode(form|fields).encode(),SECRET,OWNER,NOW,ranking_enabled=True)
    def test_exact_partial_and_clear_separate(self):
        inputs=dict(ranking_value="2",evidence_stage="PUBLISHED_RANKING",evidence_reference="https://example.invalid/protocol",evidence_revision="v1",evidence_date="2026-12-27",evidence_at="",reason="Сверка",attest="1")
        c=self.cmd("RECORD_OWNER_PLACE",**inputs);p=tender_payload(c)
        self.assertEqual(p["operation"],"RECORD_RANKING");self.assertEqual(p["ranking"]["owner_place"],2)
        self.assertEqual(set(p["ranking"]),{"owner_place","owner_place_evidence"})
        self.assertEqual(p["ranking"]["owner_place_evidence"]["result_date"],"2026-12-27")
        self.assertIsNone(p["ranking"]["owner_place_evidence"]["result_at_utc"])
        self.assertEqual(p["expected_revision"],2)
        self.assertNotIn("outcome",p);self.assertNotIn("award",p)
        p=tender_payload(self.cmd("RECORD_COMPETITOR_WINNER_PRICE",**(inputs|{"ranking_value":"18000.50","evidence_stage":"FINAL_PROTOCOL"})))
        self.assertEqual(set(p["ranking"]),{"competitor_winner_kopecks","competitor_winner_evidence"});self.assertEqual(p["ranking"]["competitor_winner_kopecks"],1800050)
        p=tender_payload(self.cmd("CLEAR_COMPETITOR_WINNER_PRICE",reason="Ошибка",attest="1"))
        self.assertEqual(p["ranking"],{"competitor_winner_kopecks":None,"competitor_winner_evidence":None})
        for patch in ({"ranking_value":"0"},{"evidence_stage":"PUBLISHED_WINNER_RESULT"},{"evidence_at":"2026-12-27T18:00:00+03:00"},{"evidence_reference":"https://example.invalid/?token=private"},{"reason":""},{"attest":""}):
            with self.assertRaises(R.FormError):self.cmd("RECORD_OWNER_PLACE",**(inputs|patch))
        form=R.issue(SECRET,"tender","RECORD_OWNER_PLACE","fixture-deal",2,NOW)
        with self.assertRaises(R.FormError):R.parse_command(urlencode(form|inputs).encode(),SECRET,OWNER,NOW)
    def test_render_sort_unknown_and_restore_gate(self):
        proof=evidence("FINAL_PROTOCOL","https://example.invalid/protocol","v1","2026-12-27","")
        row=R.TenderCard("fixture-deal",2,"Fixture","Client",submitted=True,owner_place=2,owner_place_evidence=proof,award_kopecks=1000)
        invalid=replace(row,deal_id="unknown",owner_place=1,owner_place_evidence=None,submitted=False)
        snapshot=R.RegistrySnapshot("Test",(invalid,row),(),ranking_enabled=True)
        html=R.render_registry(snapshot,SECRET,NOW)
        self.assertIn("Место участника: 2",html);self.assertIn("Место участника: не установлено",html)
        self.assertIn("Наша цена результата, ₽: 10.00",html);self.assertIn("дата 2026-12-27 (время не указано)",html)
        self.assertIn("Со слов владельца, независимо не проверено",html)
        self.assertEqual(html.count('value="RECORD_OWNER_PLACE"'),1)
        self.assertNotIn('value="REQUEST_AWM_PREPARE"',html)
        old=R.render_registry(replace(snapshot,ranking_enabled=False),SECRET,NOW)
        self.assertNotIn("Место участника:",old);self.assertNotIn('value="RECORD_OWNER_PLACE"',old)
        for direction in ("asc","desc"):
            q=R.parse_registry_query("sort=owner_place&direction="+direction,ranking_enabled=True)
            self.assertEqual(tuple(x.deal_id for x in R.registry_tender_rows(snapshot.tenders,q)),("fixture-deal","unknown"))
        with self.assertRaises(R.FormError):R.parse_registry_query("sort=owner_place")
        archived=R.render_registry(replace(snapshot,tenders=(replace(row,archived=True),)),SECRET,NOW)
        self.assertNotIn('value="CLEAR_OWNER_PLACE"',archived);self.assertNotIn('value="RECORD_OWNER_PLACE"',archived)
    def test_analysis_exact_evidence_and_no_fabricated_clock(self):
        spec=A.FieldSpec("decision.owner_place","Место","Решение","INTEGER",False,unit="rank")
        proof=evidence("FINAL_PROTOCOL","Protocol","v1","2026-12-27","")
        o=A.Observation("KNOWN",2,"OWNER",verification="UNVERIFIED",review_required=True)
        f=A.FieldValue(spec.field_id,None,(),None,o,"OWNER_ATTESTED_NOT_VERIFIED",proof)
        card=A.AnalysisCard("fixture-deal","Fixture","",2,(f,))
        html=A.render_card(card,(spec,),SECRET,NOW)
        self.assertIn("дата 2026-12-27 (время не указано)",html);self.assertIn("независимо не проверено",html)
        self.assertNotIn("Редактировать значение",html);self.assertNotIn("Факт из реестра владельца",html)
        for bad in (replace(f,effective=replace(o,as_of_utc=NOW.isoformat())),replace(f,effective=replace(o,value=0)),replace(f,canonical_evidence=None)):
            with self.assertRaises((ValueError,TypeError)):A.validate_card(replace(card,fields=(bad,)),A.specs_map((spec,)))
        unknown=replace(f,effective=A.Observation("UNKNOWN"),canonical_evidence_state="MISSING_OR_INVALID_OWNER_ATTESTATION",canonical_evidence=None)
        self.assertIn("не установлена или не подтверждена",A.render_card(replace(card,fields=(unknown,)),(spec,),SECRET,NOW))
        with self.assertRaises(ValueError):normalize(proof|{"result_at_utc":False})
if __name__=="__main__":unittest.main()
