"""Synthetic exact approval UI tests: never execute, submit or configure ARC."""
import hashlib,io,unittest
from datetime import datetime,timezone,timedelta
from email.message import Message
from urllib.parse import urlencode
from unittest.mock import Mock
from tools import company_mc_owner_tender_approvals as A
from tools import company_mc_owner_server as S
from tools.company_mc_owner_registry_bridge import OwnerBinding
from test_company_mc_owner_registry import FixtureService,Forms

class FixtureApproval:
    def __init__(self,binding):
        self.binding=binding;self.views=[];self.approvals=[];self.used=False
        self.id="1"*64;self.record="2"*64;self.ticket="YQ."+("b"*43)
        self.operation="tender_archive"
        self.expires=A.now_ms(datetime.now(timezone.utc)+timedelta(minutes=3))
    def review(self,approval_id,ctx):
        self.views.append((approval_id,ctx))
        if approval_id!=self.id or self.used:raise A.ApprovalUnavailable()
        return {"state":"OWNER_REVIEW_REQUIRED","approval_id":approval_id,"operation":self.operation,
                "exact_arguments":{"deal_id":"fixture-1","correction_reason":"<script>fixture</script>"},
                "expires_at":self.expires,"record_sha256":self.record,"review_ticket":self.ticket}
    def approve(self,i,ticket,decision,ctx):
        self.approvals.append((i,ticket,decision,ctx))
        if self.used or i!=self.id or ticket!=self.ticket or decision!="APPROVE":raise A.ApprovalUnavailable()
        self.used=True
        return {"state":"APPROVED_ONCE_RETRY_EXACT_TOOL","approval_id":i,"operation":self.operation,
                "expires_at":self.expires,"record_sha256":self.record,"executed":False}

class ApprovalUI(unittest.TestCase):
    def setUp(self):
        self.host="owner.test.ts.net:9446";self.login="owner@test.invalid"
        h=hashlib.sha256(self.login.encode()).hexdigest();actor="amc-owner:"+h[:24]
        self.cfg={"host":self.host,"owner_login_sha256":h}
        self.r=FixtureService();self.r.binding=OwnerBinding("arvectum",actor,h,"Fixture")
        self.a=FixtureApproval(A.OwnerReviewBinding(h,actor))
        self.handler=S.handler_for(self.cfg,self.r,tender_approval_service=self.a)
    def req(self,method="GET",path=A.PATH,auth=True,origin=True,body=None,klass=None):
        h=object.__new__(klass or self.handler);h.path=path;h.command=method;h.wfile=io.BytesIO();h.rfile=io.BytesIO(body or b"");h.connection=Mock()
        h.headers=Message();h.headers["Host"]=self.host
        if auth:h.headers["Tailscale-User-Login"]=self.login
        if origin:h.headers["Origin"]="https://"+self.host
        if body is not None:h.headers["Content-Type"]="application/x-www-form-urlencoded";h.headers["Content-Length"]=str(len(body))
        out={};h.send_response=lambda c:out.update(code=c);h.send_header=lambda k,v:out.update({k:v});h.end_headers=lambda:None
        getattr(h,"do_"+method)();return out,h.wfile.getvalue()
    def form(self):
        code,b=self.req(path=A.PATH+"?id="+self.a.id)
        self.assertEqual(code["code"],200);self.assertIn(b"&lt;script&gt;fixture",b);self.assertNotIn(b"<script>",b)
        return next(x for x in Forms(b).forms if x.get("csrf"))
    def test_owner_only_no_list_and_disabled_default(self):
        self.assertEqual(self.req(auth=False)[0]["code"],403);self.assertEqual(self.a.views,[])
        self.assertEqual(self.req(klass=S.handler_for(self.cfg,self.r))[0]["code"],404)
        self.assertEqual(self.req()[0]["code"],200);self.assertEqual(self.a.views,[])
        for raw in ("id=x","id="+self.a.id+"&id="+self.a.id,"operation=device_execute"):
            self.assertEqual(self.req(path=A.PATH+"?"+raw)[0]["code"],400)
        self.assertEqual(self.a.views,[])
        self.assertEqual(self.req("HEAD",A.PATH+"?id="+self.a.id)[0]["code"],200);self.assertEqual(self.a.views,[])
    def test_exact_once_csrf_origin_and_no_execution(self):
        f=self.form();ctx=self.a.views[0][1];self.assertEqual(ctx.action,"VIEW")
        self.assertEqual(ctx.binding.actor_id,self.r.binding.actor_id)
        for bad in (f,f|{"decision":"APPROVE","record_sha256":"3"*64},f|{"decision":"APPROVE","operation":"tender_restore"},
                    f|{"decision":"APPROVE","review_ticket":"YQ."+("c"*43)}):
            self.assertEqual(self.req("POST",body=urlencode(bad).encode())[0]["code"],400)
        self.assertEqual(self.req("POST",origin=False,body=urlencode(f|{"decision":"APPROVE"}).encode())[0]["code"],403)
        self.assertEqual(self.req("POST",auth=False,body=urlencode(f|{"decision":"APPROVE"}).encode())[0]["code"],403)
        self.assertEqual(self.a.approvals,[])
        h,b=self.req("POST",body=urlencode(f|{"decision":"APPROVE"}).encode())
        self.assertEqual(h["code"],200);self.assertEqual(h["Cache-Control"],"no-store")
        self.assertIn("Действие с закупкой ещё не выполнено".encode(),b)
        self.assertEqual(len(self.a.approvals),1);ctx=self.a.approvals[0][3]
        self.assertEqual((ctx.action,ctx.record_sha256,ctx.decision),("APPROVE",self.a.record,"APPROVE"))
        self.assertEqual(self.a.approvals[0][1],self.a.ticket);self.assertEqual(self.r.calls,[])
        self.assertEqual(self.req("POST",body=urlencode(f|{"decision":"APPROVE"}).encode())[0]["code"],409)
        self.assertEqual(self.r.calls,[])
    def test_forbidden_operation_and_scope_binding(self):
        self.a.operation="device_execute"
        self.assertEqual(self.req(path=A.PATH+"?id="+self.a.id)[0]["code"],409);self.assertEqual(self.a.approvals,[])
        h="9"*64;self.a.binding=A.OwnerReviewBinding(h,"amc-owner:"+h[:24])
        with self.assertRaises(ValueError):S.handler_for(self.cfg,self.r,tender_approval_service=self.a)

if __name__=="__main__":unittest.main()
