"""Narrow exact WON-only admission tests; synthetic owner/native input, no writes."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlencode
import unittest

from tools import company_mc_owner_tender_batch_review as B
from tools import company_mc_owner_tender_batch_page as U
from tools import company_mc_owner_tender_batch_service as A
from tools import company_mc_owner_tender_approvals as N
from tools import company_mc_owner_server as S
from test_company_mc_owner_tender_batch_page import setup, FormParser, NOW, HOST, SECRET
from test_company_mc_owner_tender_batch_service import BIND, DIGEST, FakeNative, Registry
import test_company_mc_owner_tender_batch_service as fixture_service
from test_company_mc_owner_tender_batch_review import receipt


def pinned(reviews,rows):
    return B.WonReviewScope("c"*64,tuple((B.sha(B.encode(r["exact_arguments"])),B.sha(B.encode(v))) for r,v in zip(reviews,rows)))


def won_fixture():
    _,_,reviews,rows,_=setup()
    reviews,rows=reviews[:4],rows[:4]
    for n,(review,row) in enumerate(zip(reviews,rows),1):
        c=review["exact_arguments"]["command"];c.pop("submit")
        c.update(operation="RECORD_OUTCOME",outcome={"owner_outcome":"WON"},expected_revision=2,
                 evidence_ref=f"owner-chat:00000000-0000-0000-0000-{n:012d}")
        row.update(revision=2,submitted=True,reported_contract_state="SIGNED",
                   reported_contract_kopecks=1200000,award_kopecks=None,outcome_date=None,
                   outcome_at_utc=None,owner_place=None,competitor_winner_kopecks=None)
    ids=[r["approval_id"] for r in reviews]
    return ids,reviews,rows,pinned(reviews,rows)


class WonPure(unittest.TestCase):
    def test_exact_four_only_scope_and_page_no_other_fields(self):
        ids,reviews,rows,scope=won_fixture()
        with self.assertRaises(N.ApprovalFormError):
            B.build_batch(BIND,ids,reviews,NOW)
        m=B.build_batch(BIND,ids,reviews,NOW,won_scope=scope)
        p=U.build_review_page(m,BIND,m.digest,rows,NOW,won_scope=scope)
        self.assertEqual(m.checked()["schema"],"amc.tender-won-batch-review/1")
        for row in p.checked()["rows"]:
            self.assertEqual(row["current"]["submitted"],True)
            self.assertEqual(row["proposed"],{**row["current"],"owner_outcome":"WON"})
            self.assertIsNone(row["proposed"]["award_kopecks"])
        html=U.render_candidate(p,BIND,p.digest,HOST,SECRET,NOW,won_scope=scope)
        self.assertEqual(html.count("Результат: ожидается → победа"),4)
        self.assertIn("Подтвердить все 4 точные операции",html)
        self.assertIn("Цена победителя, дата и место остаются неизвестными",html)
        self.assertIn("AWM не запускается",html)
        self.assertNotIn("review_ticket",html)
        with self.assertRaises(N.ApprovalFormError):
            U.render_candidate(p,BIND,p.digest,HOST,SECRET,NOW)
        self.assertEqual(B.validate_batch_selection(m,BIND,m.digest,ids,U.DECISION,reviews,rows,NOW,won_scope=scope)["state"],"EXACT_BATCH_SELECTION_MATCHED_NOT_APPROVED")

    def test_wrong_outcome_extra_fields_mixed_and_unpinned_rejected(self):
        ids,reviews,rows,scope=won_fixture()
        for change in (
            lambda c:c.update(outcome={"owner_outcome":"LOST"}),
            lambda c:c["outcome"].update(award_kopecks=1200000),
            lambda c:c["outcome"].update(outcome_date="2026-12-10"),
            lambda c:c["outcome"].update(ranking={"owner_place":1}),
            lambda c:c.update(decision={"owner_decision":"GO"}),
            lambda c:c.update(operation="REQUEST_AWM_PREPARE"),
            lambda c:c.update(evidence_ref="unverified"),
        ):
            rr=deepcopy(reviews); change(rr[0]["exact_arguments"]["command"])
            # A freshly hashed invalid command shape is still not admissible.
            with self.assertRaises(N.ApprovalFormError):
                B.build_batch(BIND,ids,rr,NOW,won_scope=pinned(rr,rows))
        rr=deepcopy(reviews);rr[0]["exact_arguments"]["command"]["correction_reason"]="new"
        with self.assertRaises(N.ApprovalFormError):
            B.build_batch(BIND,ids,rr,NOW,won_scope=scope)
        with self.assertRaises(N.ApprovalFormError):
            B.build_batch(BIND,ids[:3],reviews[:3],NOW,won_scope=scope)
        rr=deepcopy(reviews);c=rr[0]["exact_arguments"]["command"];c.pop("outcome");c.update(operation="RECORD_SUBMITTED",submit={})
        with self.assertRaises(N.ApprovalFormError):
            B.build_batch(BIND,ids,rr,NOW,won_scope=pinned(rr,rows))

    def test_explicit_current_conditions_even_if_hash_pinned(self):
        ids,reviews,rows,scope=won_fixture()
        for attr,value in (("reported_contract_state",None),("reported_contract_state","EXECUTION"),
            ("submitted",False),("owner_outcome","WON"),("revision",3),("reported_lot","lot-2"),
            ("owner_place",1),("award_kopecks",1200000),("handoffs",[{}]),("owner_decision","NO_GO"),
            ("outcome_date","2026-12-10"),("reported_contract_kopecks",None)):
            changed=deepcopy(rows);changed[0][attr]=value
            bad=pinned(reviews,changed);m=B.build_batch(BIND,ids,reviews,NOW,won_scope=bad)
            with self.subTest(attr=attr),self.assertRaises(N.ApprovalFormError):
                U.build_review_page(m,BIND,m.digest,changed,NOW,won_scope=bad)
        altered=deepcopy(rows);altered[0]["title"]="different title"
        m=B.build_batch(BIND,ids,reviews,NOW,won_scope=scope)
        with self.assertRaises(N.ApprovalFormError):
            U.build_review_page(m,BIND,m.digest,altered,NOW,won_scope=scope)



class WonRoute(unittest.TestCase):
    req=fixture_service.HandlerTests.req
    post=fixture_service.HandlerTests.post
    form=fixture_service.HandlerTests.form
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.ids,reviews,rows,scope=won_fixture()
        self.cfg={"owner_login_sha256":DIGEST,"host":HOST}
        self.native=FakeNative(reviews);self.registry=Registry(rows)
        self.adapter=A.OwnerBatchApprovalService(binding=BIND,port=self.native,registry_port=self.registry,
            host=HOST,ledger=A.BatchLedger(Path(self.temp.name).resolve(strict=True)),clock=lambda:NOW,won_scope=scope)
        self.handler=S.handler_for(self.cfg,self.registry,tender_approval_service=self.native,tender_batch_approval_service=self.adapter)
    def tearDown(self):self.temp.cleanup()
    def test_exact_four_native_approvals_only(self):
        f=self.form();h,html=self.post(f)
        self.assertEqual(h["code"],200,html)
        self.assertIn("4/4 разрешений ARC подтверждено",html)
        self.assertEqual([x for x,_ in self.native.approvals],self.ids)
        self.assertEqual(self.registry.writes,0)
        self.assertEqual(self.post(f)[0]["code"],200)
        self.assertEqual(len(self.native.approvals),4)
    def test_partial_receipt_and_no_repeat(self):
        f=self.form();self.native.fail_at=2
        h,html=self.post(f);self.assertEqual(h["code"],409)
        self.assertIn("1/4 разрешений ARC подтверждено",html)
        self.assertIn("Ответ не подтверждён",html)
        self.assertEqual(len(self.native.approvals),2)
        self.assertEqual(self.post(f)[0]["code"],409)
        self.assertEqual(len(self.native.approvals),2)
        self.assertEqual(self.registry.writes,0)
    def test_scope_default_absent_won_denied_before_any_approval(self):
        self.adapter.won_scope=None
        h,_=self.req()
        self.assertEqual(h["code"],409)
        self.assertEqual(self.native.approvals,[])
        self.assertEqual(self.registry.writes,0)

if __name__=="__main__":unittest.main()
