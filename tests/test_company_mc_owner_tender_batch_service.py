"""Actual candidate handler with fake native ports; no real credentials or ARC."""
from copy import deepcopy
from datetime import datetime, timezone
from email.message import Message
import hashlib
import io
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock
from urllib.parse import urlencode
import unittest

from tools import company_mc_owner_server as S
from tools import company_mc_owner_tender_approvals as N
from tools import company_mc_owner_tender_batch_service as A
from tools import company_mc_owner_tender_batch_page as U
from tools.company_mc_owner_registry_bridge import OwnerBinding
from test_company_mc_owner_tender_batch_page import setup, FormParser
from test_company_mc_owner_tender_batch_review import NOW,receipt

LOGIN="batch-fixture@example.invalid"
DIGEST=hashlib.sha256(LOGIN.encode()).hexdigest()
BIND=N.OwnerReviewBinding(DIGEST,"amc-owner:"+DIGEST[:24])
HOST="owner.test.ts.net:9446"


class FakeNative:
    def __init__(self,rows):
        self.binding=BIND;self.rows={r["approval_id"]:r for r in rows}
        self.views=[];self.approvals=[];self.fail_at=None;self.after_approve=None
    def review(self,approval_id,ctx):
        assert ctx.action=="VIEW" and ctx.binding==BIND and ctx.approval_id==approval_id
        self.views.append((approval_id,ctx))
        return deepcopy(self.rows[approval_id])
    def approve(self,approval_id,ticket,decision,ctx):
        assert ctx.action=="APPROVE" and ctx.binding==BIND and ctx.approval_id==approval_id
        r=self.rows[approval_id]
        assert decision=="APPROVE" and ticket==r["review_ticket"]
        assert ctx.record_sha256==r["record_sha256"] and ctx.review_ticket_sha256==N.digest(ticket)
        assert approval_id not in [a for a,_ in self.approvals]
        self.approvals.append((approval_id,ctx))
        if self.after_approve:self.after_approve(len(self.approvals))
        if len(self.approvals)==self.fail_at:raise OSError("synthetic uncertain")
        return receipt(r)


class Registry:
    def __init__(self,rows):
        self.binding=OwnerBinding("arvectum",BIND.actor_id,DIGEST,"Synthetic")
        self.tenders=self;self.rows=rows;self.reads=0;self.writes=0
    def list(self):
        self.reads+=1;return deepcopy(self.rows)
    def command(self,*args,**kw):
        self.writes+=1;raise AssertionError("No registry writes in batch approval")
    def execute(self,*args,**kw):
        self.writes+=1;raise AssertionError("No registry writes in batch approval")


def make_services(path,host=HOST):
    _,ids,reviews,rows,_=setup()
    native=FakeNative(reviews);registry=Registry(rows)
    cfg={"owner_login_sha256":DIGEST,"host":host}
    adapter=A.OwnerBatchApprovalService(binding=BIND,port=native,registry_port=registry,
             host=host,ledger=A.BatchLedger(path),clock=lambda:NOW)
    return cfg,ids,native,registry,adapter


class HandlerTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.path=Path(self.temp.name).resolve(strict=True)
        self.cfg,self.ids,self.native,self.registry,self.adapter=make_services(self.path)
        self.handler=S.handler_for(self.cfg,self.registry,tender_approval_service=self.native,
                                   tender_batch_approval_service=self.adapter)
    def tearDown(self):self.temp.cleanup()
    def req(self,method="GET",url=None,body=None,origin=True,owner=True,host=True,klass=None):
        h=object.__new__(klass or self.handler);h.path=url or U.PATH+"?ids="+",".join(self.ids)
        h.command=method;h.wfile=io.BytesIO();h.rfile=io.BytesIO(body or b"");h.connection=Mock()
        h.headers=Message();h.headers["Host"]=HOST if host else "bad.test"
        if owner:h.headers["Tailscale-User-Login"]=LOGIN
        if origin:h.headers["Origin"]="https://"+HOST
        if body is not None:h.headers["Content-Type"]="application/x-www-form-urlencoded";h.headers["Content-Length"]=str(len(body))
        status={};h.send_response=lambda c:status.update(code=c);h.send_header=lambda k,v:status.update({k:v});h.end_headers=lambda:None
        getattr(h,"do_"+method)()
        return status,h.wfile.getvalue().decode("utf-8")
    def form(self):
        h,html=self.req()
        self.assertEqual(h["code"],200)
        self.assertEqual(h["Referrer-Policy"],"same-origin")
        fs=FormParser(html).forms
        self.assertEqual(len(fs),1)
        self.assertEqual(self.native.approvals,[])
        return fs[0]["fields"]|{"decision":U.DECISION}
    def post(self,f,**kw):
        return self.req("POST",U.PATH,urlencode(f).encode(),**kw)

    def test_disabled_default_and_owner_head_origin(self):
        default=S.handler_for(self.cfg,self.registry,tender_approval_service=self.native)
        self.assertEqual(self.req(klass=default)[0]["code"],404)
        self.assertEqual(self.req(owner=False)[0]["code"],403)
        self.assertEqual(self.req(host=False)[0]["code"],403)
        self.assertEqual(self.req("HEAD")[0]["code"],200)
        self.assertEqual(self.native.views,[])
        self.assertEqual(self.req(url=U.PATH+"?ids="+",".join([self.ids[0]]*2))[0]["code"],400)
        self.assertEqual(self.native.views,[])
        f=self.form();n=len(self.native.views)
        for kwargs in ({"owner":False},{"origin":False},{"host":False}):
            self.assertEqual(self.post(f,**kwargs)[0]["code"],403)
        for k,v in (("decision","OK"),("csrf","a"*64),("selected_ids",",".join(self.ids[:4]))):
            self.assertEqual(self.post(f|{k:v})[0]["code"],409)
        self.assertEqual(len(self.native.views),n)
        self.assertEqual(self.native.approvals,[])
        self.assertEqual(self.registry.writes,0)

    def test_one_post_five_native_contexts_durable_no_retry_or_write(self):
        f=self.form()
        h,html=self.post(f)
        self.assertEqual(h["code"],200,html)
        self.assertIn("5/5 разрешений ARC подтверждено",html)
        self.assertIn("Работа с карточками ещё не выполнена",html)
        self.assertEqual([x for x,_ in self.native.approvals],self.ids)
        self.assertEqual(len({ctx.nonce for _,ctx in self.native.approvals}),5)
        self.assertEqual(len(self.native.views),15)
        self.assertEqual(self.registry.writes,0)
        paths=list(self.path.iterdir())
        self.assertEqual(len(paths),12)
        self.assertTrue(all(p.stat().st_mode&0o777==0o600 for p in paths))
        self.assertEqual(self.post(f)[0]["code"],200)
        self.assertEqual(len(self.native.approvals),5)
        self.assertEqual(len(self.native.views),15)
        self.assertEqual(self.registry.writes,0)
        self.assertIn("5/5",self.req(url=U.PATH+"?status="+f["nonce"])[1])



    def test_partial_uncertainty_durable_status_and_restart_no_repeat(self):
        f=self.form();self.native.fail_at=2
        h,html=self.post(f)
        self.assertEqual(h["code"],409)
        self.assertIn("1/5 разрешений ARC подтверждено",html)
        self.assertIn("Ответ не подтверждён",html)
        self.assertIn("Не запрашивалось",html)
        self.assertEqual(len(self.native.approvals),2)
        self.assertEqual(self.post(f)[0]["code"],409)
        self.assertEqual(len(self.native.approvals),2)
        # New in-memory CSRF secret cannot authorize old POST on restart.
        adapter=A.OwnerBatchApprovalService(binding=BIND,port=self.native,registry_port=self.registry,
                   host=HOST,ledger=A.BatchLedger(self.path),clock=lambda:NOW)
        handler=S.handler_for(self.cfg,self.registry,tender_approval_service=self.native,tender_batch_approval_service=adapter)
        self.assertEqual(self.post(f,klass=handler)[0]["code"],409)
        h,html=self.req(url=U.PATH+"?status="+f["nonce"],klass=handler)
        self.assertEqual(h["code"],409)
        self.assertIn("1/5 разрешений ARC подтверждено",html)
        self.assertEqual(len(self.native.approvals),2)
        self.assertEqual(self.registry.writes,0)

    def test_changed_current_before_first_and_during_batch_hold(self):
        f=self.form();self.registry.rows[0]["revision"]=2
        self.assertEqual(self.post(f)[0]["code"],409)
        self.assertEqual(self.native.approvals,[])
        self.assertIsNone(self.adapter.ledger.get(f["nonce"],"claim"))
        self.registry.rows[0]["revision"]=1
        # First normal native grant succeeds; second selected row changes.
        self.native.after_approve=lambda n:self.registry.rows[1].update(revision=2) if n==1 else None
        h,html=self.post(f)
        self.assertEqual(h["code"],409)
        self.assertIn("1/5 разрешений ARC подтверждено",html)
        self.assertEqual(len(self.native.approvals),1)
        self.assertIsNone(self.adapter.ledger.get(f["nonce"],"intent-1"))
        self.assertEqual(self.registry.writes,0)

    def test_native_ticket_changed_no_claim_and_no_approval(self):
        f=self.form()
        self.native.rows[self.ids[1]]["review_ticket"]="YQ."+"x"*43
        self.assertEqual(self.post(f)[0]["code"],409)
        self.assertEqual(self.native.approvals,[])
        self.assertIsNone(self.adapter.ledger.get(f["nonce"],"claim"))

    def test_receipt_loss_after_dispatch_unknown_and_no_repeat(self):
        f=self.form()
        original=self.adapter.ledger.put
        def broken(n,suffix,value):
            if suffix=="receipt-0":raise OSError("synthetic local receipt failure")
            return original(n,suffix,value)
        self.adapter.ledger.put=broken
        h,html=self.post(f)
        self.assertEqual(h["code"],409)
        self.assertIn("0/5 разрешений ARC подтверждено",html)
        self.assertIn("Ответ не подтверждён",html)
        self.assertEqual(len(self.native.approvals),1)
        self.assertIsNotNone(self.adapter.ledger.get(f["nonce"],"intent-0"))
        self.assertIsNone(self.adapter.ledger.get(f["nonce"],"receipt-0"))
        self.assertEqual(self.post(f)[0]["code"],409)
        self.assertEqual(len(self.native.approvals),1)

    def _expiry_race(self,index):
        f=self.form()
        earliest=min(r["expires_at"] for r in self.native.rows.values())
        self.assertGreater(self.native.rows[self.ids[index]]["expires_at"],earliest)
        clock=[NOW]
        self.adapter.clock=lambda:clock[0]
        original=self.adapter.ledger.put
        def delayed(n,suffix,value):
            original(n,suffix,value)  # intent has already been durably written
            if suffix=="intent-"+str(index):
                clock[0]=datetime.fromtimestamp(earliest/1000,timezone.utc)
        self.adapter.ledger.put=delayed
        h,html=self.post(f)
        self.assertEqual(h["code"],409)
        self.assertEqual(len(self.native.approvals),index)
        self.assertIn(f"{index}/5 разрешений ARC подтверждено",html)
        self.assertIn("срок пакета истёк до вызова ARC",html)
        marker=self.adapter.ledger.get(f["nonce"],"receipt-"+str(index))["response"]
        self.assertEqual(marker["state"],"NOT_DISPATCHED_BATCH_EXPIRED")
        self.assertEqual(marker["observed_at_ms"],earliest)
        for j in range(index+1,5):
            self.assertIsNone(self.adapter.ledger.get(f["nonce"],"intent-"+str(j)))
        self.assertEqual(self.post(f)[0]["code"],409)
        self.assertEqual(len(self.native.approvals),index)
        self.assertEqual(self.registry.writes,0)
        self.assertIn("срок пакета истёк до вызова ARC",self.req(url=U.PATH+"?status="+f["nonce"])[1])

    def test_expiry_crossed_after_durable_first_intent(self):
        self._expiry_race(0)

    def test_expiry_crossed_after_durable_second_intent(self):
        self._expiry_race(1)

    def test_expiry_crossed_after_durable_fourth_intent(self):
        self._expiry_race(3)

    def test_expiry_crossed_during_context_creation(self):
        f=self.form()
        earliest=min(r["expires_at"] for r in self.native.rows.values())
        clock=[NOW];self.adapter.clock=lambda:clock[0]
        original=N.verified_context
        def delayed(binding,action,*args,**kw):
            ctx=original(binding,action,*args,**kw)
            if action=="APPROVE":
                clock[0]=datetime.fromtimestamp(earliest/1000,timezone.utc)
            return ctx
        N.verified_context=delayed
        try:
            h,html=self.post(f)
            self.assertEqual(h["code"],409)
            self.assertIn("срок пакета истёк до вызова ARC",html)
            self.assertEqual(self.native.approvals,[])
        finally:
            N.verified_context=original

    def test_ledger_claim_exclusive_and_symlink_safe(self):
        ledger=self.adapter.ledger
        nonce="f"*32
        ledger.put(nonce,"claim",{"fixture":1})
        with self.assertRaises(FileExistsError):
            ledger.put(nonce,"claim",{"fixture":2})
        self.assertEqual(ledger.get(nonce,"claim"),{"fixture":1})
        link=self.path/(nonce+".plan.json")
        link.symlink_to(self.path/(nonce+".claim.json"))
        with self.assertRaises(OSError):ledger.get(nonce,"plan")
        os.chmod(self.path,0o755)
        with self.assertRaises(N.ApprovalFormError):ledger.get(nonce,"claim")
        os.chmod(self.path,0o700)

if __name__=="__main__":unittest.main()

