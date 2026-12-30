"""Synthetic batch contract tests; no native calls or production changes."""
from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timezone, timedelta
import unittest
from tools import company_mc_owner_tender_approvals as N
from tools import company_mc_owner_tender_batch_review as B

NOW=datetime(2026,12,30,18,40,tzinfo=timezone.utc)
BIND=N.OwnerReviewBinding("a"*64,"amc-owner:"+"a"*24)

def review(n):
    return {"state":"OWNER_REVIEW_REQUIRED","approval_id":f"{n:064x}",
        "operation":"tender_update","exact_arguments":{"correlation_id":f"correlation:{n}",
        "command":{"operation":"RECORD_SUBMITTED","deal_id":f"DL-{n}","expected_revision":1,
        "idempotency_key":f"fixture-key:{n}","evidence_ref":f"owner-chat:{n}",
        "correction_reason":"Owner reported submission","submit":{}}},
        "expires_at":N.now_ms(NOW+timedelta(seconds=180-n)),
        "record_sha256":f"{n+16:064x}","review_ticket":"YQ."+str(n)*43}

def fixture():
    r=[review(n) for n in range(1,6)]
    ids=[x["approval_id"] for x in r]
    return B.build_batch(BIND,ids,r,NOW),ids,r

def current_rows(r):
    return [{"organization_id":"arvectum","source":"OWNER_REPORTED",
      "deal_id":x["exact_arguments"]["command"]["deal_id"],
      "revision":x["exact_arguments"]["command"]["expected_revision"],
      "archived":False,"submitted":False,"owner_outcome":"PENDING",
      "owner_decision":"UNDECIDED","handoffs":[],"reported_lot":None,
      "submitted_at_utc":None,"submitted_date":None,
      "identity":{"lot_confirmed":False,"lot_id":None}} for x in r]

def receipt(r):
    return {"state":"APPROVED_ONCE_RETRY_EXACT_TOOL","approval_id":r["approval_id"],
        "operation":r["operation"],"expires_at":r["expires_at"],
        "record_sha256":r["record_sha256"],"executed":False}

class BatchContract(unittest.TestCase):
    def test_five_immutable_page_and_exact_only(self):
        b,ids,r=fixture()
        p=B.project_owner_page(b,BIND,b.digest,NOW)
        self.assertEqual([x["approval_id"] for x in p["rows"]],ids)
        self.assertEqual(p["expires_at"],min(x["expires_at"] for x in r))
        self.assertNotIn("review_ticket",str(p))
        self.assertNotIn("YQ.",str(p))
        self.assertTrue(all(x["action"]=="RECORD_SUBMITTED" for x in p["rows"]))
        self.assertEqual(p["rows"][0]["args_sha256"],B.sha(B.encode(r[0]["exact_arguments"])))
        self.assertFalse(p["execution_performed"])
        out=B.validate_batch_selection(b,BIND,b.digest,ids,"APPROVE_EXACT_BATCH",r,current_rows(r),NOW)
        self.assertEqual(out["state"],"EXACT_BATCH_SELECTION_MATCHED_NOT_APPROVED")
        self.assertTrue(out["native_approval_required_per_operation"])
        self.assertFalse(out["execution_performed"])
        r[0]["exact_arguments"]["command"]["expected_revision"]=2
        self.assertEqual(B.project_owner_page(b,BIND,b.digest,NOW),p)
        with self.assertRaises(N.ApprovalFormError):
            B.validate_batch_selection(b,BIND,b.digest,ids,"APPROVE_EXACT_BATCH",r,current_rows(r),NOW)

    def test_selection_changed_or_chat_ok_rejected(self):
        b,ids,r=fixture()
        for selected,decision in ((ids[:4],"APPROVE_EXACT_BATCH"),(ids[::-1],"APPROVE_EXACT_BATCH"),
                (ids,"OK"),(ids,"APPROVE"),([ids[0]]*5,"APPROVE_EXACT_BATCH")):
            with self.subTest(selected=selected,decision=decision),self.assertRaises(N.ApprovalFormError):
                B.validate_batch_selection(b,BIND,b.digest,selected,decision,r,current_rows(r),NOW)

    def test_mutation_actor_digest_ticket_expiry_rejected(self):
        b,ids,r=fixture()
        for attr,new in (("record_sha256","e"*64),("expires_at",r[0]["expires_at"]-1000),
                         ("review_ticket","YQ."+"x"*43)):
            c=deepcopy(r);c[0][attr]=new
            with self.subTest(attr=attr),self.assertRaises(N.ApprovalFormError):
                B.validate_batch_selection(b,BIND,b.digest,ids,"APPROVE_EXACT_BATCH",c,current_rows(r),NOW)
        for attr,new in (("expected_revision",2),("evidence_ref","different"),("deal_id","DL-CHANGED"),
                        ("idempotency_key","other-key")):
            c=deepcopy(r);c[0]["exact_arguments"]["command"][attr]=new
            with self.subTest(attr=attr),self.assertRaises(N.ApprovalFormError):
                B.validate_batch_selection(b,BIND,b.digest,ids,"APPROVE_EXACT_BATCH",c,current_rows(r),NOW)
        other=N.OwnerReviewBinding("b"*64,"amc-owner:"+"b"*24)
        for candidate,binding,digest,now in ((b,other,b.digest,NOW),(b,BIND,"f"*64,NOW),
                (b,BIND,b.digest,NOW+timedelta(minutes=3)),(replace(b,raw=b.raw+b" "),BIND,b.digest,NOW)):
            with self.assertRaises(N.ApprovalFormError):
                B.project_owner_page(candidate,binding,digest,now)

    def test_fresh_actual_current_preimage_cas_and_scope(self):
        b,ids,r=fixture()
        for attr,val in (("revision",2),("organization_id","sionika"),
            ("submitted",True),("archived",True),("owner_outcome","WON"),
            ("owner_decision","NO_GO"),("reported_lot","lot-2")):
            rows=current_rows(r);rows[0][attr]=val
            with self.subTest(attr=attr),self.assertRaises(N.ApprovalFormError):
                B.validate_batch_selection(b,BIND,b.digest,ids,"APPROVE_EXACT_BATCH",r,rows,NOW)
        with self.assertRaises(N.ApprovalFormError):
            B.validate_batch_selection(b,BIND,b.digest,ids,"APPROVE_EXACT_BATCH",r,[],NOW)

    def test_no_other_scope_or_side_effect(self):
        _,ids,r=fixture()
        for edit in (
            lambda v:v[0].update(operation="tender_archive"),
            lambda v:v[0]["exact_arguments"]["command"].update(operation="RECORD_OUTCOME"),
            lambda v:v[0]["exact_arguments"]["command"].update(submit={"offer_kopecks":123}),
            lambda v:v[0]["exact_arguments"]["command"].update(submit=None),
            lambda v:v[0]["exact_arguments"]["command"].update(expected_revision=True),
            lambda v:v[0]["exact_arguments"].update(organization_id="other"),
            lambda v:v[0]["exact_arguments"]["command"].update(deal_id="DL-2"),
            lambda v:v[0]["exact_arguments"]["command"].update(idempotency_key="fixture-key:2"),
            lambda v:v[0]["exact_arguments"].update(correlation_id="correlation:2"),
            lambda v:v[0].update(review_ticket=v[1]["review_ticket"]),
        ):
            c=deepcopy(r);edit(c)
            with self.assertRaises(N.ApprovalFormError):
                B.build_batch(BIND,ids,c,NOW)
        for ii,rr in ((ids[:1],r[:1]),([ids[0]]*5,r)):
            with self.assertRaises(N.ApprovalFormError):
                B.build_batch(BIND,ii,rr,NOW)


    def test_receipts_not_execution(self):
        b,ids,r=fixture()
        attempts=[{"approval_id":x["approval_id"],"response":receipt(x)} for x in r]
        out=B.reconcile_native_receipts(b,BIND,b.digest,attempts,reviewed_at=NOW,now=NOW)
        self.assertEqual(out["state"],"ALL_NATIVE_APPROVAL_RECEIPTS_CONFIRMED_NOT_EXECUTED")
        self.assertEqual(out["confirmed_approval_receipts"],5)
        self.assertFalse(out["execution_performed"])
        self.assertFalse(out["atomic_batch"])
        self.assertFalse(out["retry_automatically"])

    def test_partial_uncertain_no_replay_or_subsequent_claim(self):
        b,ids,r=fixture()
        attempts=[{"approval_id":ids[0],"response":receipt(r[0])},{"approval_id":ids[1],"response":None}]
        out=B.reconcile_native_receipts(b,BIND,b.digest,attempts,reviewed_at=NOW,now=NOW)
        self.assertEqual(out["confirmed_approval_receipts"],1)
        self.assertEqual([x["state"] for x in out["rows"]],
                         ["NATIVE_APPROVAL_RECEIPT_CONFIRMED","UNCERTAIN_NATIVE_RESULT_RECONCILE"]+["NOT_ATTEMPTED"]*3)
        attempts.append({"approval_id":ids[2],"response":receipt(r[2])})
        out=B.reconcile_native_receipts(b,BIND,b.digest,attempts,reviewed_at=NOW,now=NOW)
        self.assertEqual(out["rows"][2]["state"],"HOLD_AFTER_UNCERTAIN_PREDECESSOR")
        self.assertEqual(out["confirmed_approval_receipts"],1)
        self.assertFalse(out["retry_automatically"])

    def test_exact_expired_not_dispatched_marker_not_grant_or_unknown(self):
        b,ids,r=fixture()
        deadline=min(x["expires_at"] for x in r)
        marker={"state":"NOT_DISPATCHED_BATCH_EXPIRED","approval_id":ids[0],
                "record_sha256":r[0]["record_sha256"],"observed_at_ms":deadline}
        attempts=[{"approval_id":ids[0],"response":marker}]
        later=NOW+timedelta(minutes=3)
        out=B.reconcile_native_receipts(b,BIND,b.digest,attempts,reviewed_at=NOW,now=later)
        self.assertEqual(out["rows"][0]["state"],"NOT_DISPATCHED_BATCH_EXPIRED")
        self.assertEqual(out["confirmed_approval_receipts"],0)
        self.assertFalse(out["retry_automatically"])
        out=B.reconcile_native_receipts(b,BIND,b.digest,attempts,reviewed_at=NOW,now=NOW)
        self.assertEqual(out["rows"][0]["state"],"UNCERTAIN_NATIVE_RESULT_RECONCILE")
        for bad in (marker|{"record_sha256":"f"*64},marker|{"observed_at_ms":deadline-1}):
            out=B.reconcile_native_receipts(b,BIND,b.digest,[{"approval_id":ids[0],"response":bad}],reviewed_at=NOW,now=later)
            self.assertEqual(out["rows"][0]["state"],"UNCERTAIN_NATIVE_RESULT_RECONCILE")

    def test_bad_receipt_and_expired_batch_hold(self):
        b,ids,r=fixture()
        for attr,value in (("record_sha256","f"*64),("approval_id",ids[1]),
                          ("expires_at",r[0]["expires_at"]+1),("executed",True)):
            response=receipt(r[0]);response[attr]=value
            out=B.reconcile_native_receipts(b,BIND,b.digest,[{"approval_id":ids[0],"response":response}],
                                          reviewed_at=NOW,now=NOW)
            self.assertEqual(out["confirmed_approval_receipts"],0)
            self.assertEqual(out["rows"][0]["state"],"UNCERTAIN_NATIVE_RESULT_RECONCILE")
        out=B.reconcile_native_receipts(b,BIND,b.digest,[{"approval_id":ids[0],"response":receipt(r[0])}],
                                       reviewed_at=NOW,now=NOW+timedelta(minutes=3))
        self.assertEqual(out["state"],"HOLD_EXPIRED_RECONCILE")
        self.assertEqual(out["confirmed_approval_receipts"],1)
        self.assertFalse(out["retry_automatically"])

if __name__=="__main__":unittest.main()
