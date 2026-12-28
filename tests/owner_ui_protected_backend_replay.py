"""Optional exact TA/AMC joint synthetic HTTP form witness.

Only explicit disposable fixture sessions are injected. No environment DSN,
real owner, external request, real device or live route. Run with reviewed TA
fixtures on PYTHONPATH and test dependencies available.
"""
from copy import deepcopy
from email.message import Message
from html.parser import HTMLParser
import hashlib,io
from urllib.parse import urlencode
from unittest.mock import Mock
from sqlalchemy import select,func
from src.modules.owner_manual_register import owner_ui_policy,service,schemas,analysis_service,analysis_schemas
from src.modules.owner_manual_register.analysis_catalog import CATALOG_V12_PATH
from src.modules.owner_manual_register.mutation_models import OwnerMutationPreimage
from src.modules.owner_manual_register.models import OwnerManualTenderEvent,OwnerContractHandoff
from tools import company_mc_owner_server as S
from tools.company_mc_owner_registry_bridge import OwnerBinding,OwnerRegistryBridge,LocalTenderPort
from tools.company_mc_owner_analysis_bridge import LocalAnalysisPort

class Forms(HTMLParser):
    def __init__(self,body):
        super().__init__();self.forms=[];self.current=None;self.feed(body.decode())
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="form" and a.get("method")=="post":self.current={};self.forms.append(self.current)
        if tag=="input" and self.current is not None and a.get("type")=="hidden":self.current[a["name"]]=a["value"]
    def handle_endtag(self,tag):
        if tag=="form":self.current=None

def run(base,svc,sessions):
    login="fixture-owner@example.invalid";host="owner.test.ts.net:9446"
    binding=OwnerBinding("arvectum","fixture-owner",hashlib.sha256(login.encode()).hexdigest(),"Fixture")
    principal=service.OwnerPrincipal("arvectum","fixture-owner","owner")
    allowed=True;authority_calls=[]
    def authority():
        authority_calls.append(True)
        if not allowed:raise PermissionError("fixture policy revoked")
        return svc.authority
    def make(policy=owner_ui_policy,prepare_consumer=None):
        tp=LocalTenderPort(binding,principal,sessions,service,schemas.Command,base.clock,owner_ui_policy=policy,
            owner_ui_catalog=base.catalog,append_authority_factory=authority,protected_mutations_required=True,prepare_consumer=prepare_consumer)
        registry=OwnerRegistryBridge(binding,tp,ranking_enabled=True)
        ap=LocalAnalysisPort(binding=binding,principal=principal,session_factory=sessions,registry_service=service,
            analysis_service=analysis_service,analysis_schemas=analysis_schemas,catalog=base.catalog,
            catalog_raw=CATALOG_V12_PATH.read_bytes(),catalog_sha=base.catalog.sha256,catalog_version="1.2.0",clock=base.clock,
            owner_ui_policy=policy,append_authority_factory=authority,protected_mutations_required=True)
        h=S.handler_for({"host":host,"owner_login_sha256":binding.owner_identity_sha256},registry,ap)
        return registry,ap,h
    reg,analysis,handler=make()
    def request(path="/registry",method="GET",form=None,auth=True,origin=True,hclass=None):
        b=urlencode(form).encode() if form is not None else b""
        h=object.__new__(hclass or handler);h.path=path;h.command=method;h.wfile=io.BytesIO();h.rfile=io.BytesIO(b);h.connection=Mock()
        h.headers=Message();h.headers["Host"]=host
        if auth:h.headers["Tailscale-User-Login"]=login
        if origin:h.headers["Origin"]="https://"+host
        if form is not None:h.headers["Content-Type"]="application/x-www-form-urlencoded";h.headers["Content-Length"]=str(len(b))
        ret={};h.send_response=lambda c:ret.update(code=c);h.send_header=lambda k,v:ret.update({k:v});h.end_headers=lambda:None
        getattr(h,"do_"+method)();return ret["code"],h.wfile.getvalue()
    def form(action,*,path="/registry",rid=None,field=None,hclass=None):
        status,body=request(path,hclass=hclass);assert status==200,status
        return next(f for f in Forms(body).forms if f.get("action",f.get("operation"))==action
            and (rid is None or f.get("record_id",f.get("deal_id"))==rid) and (field is None or f.get("field_id")==field))
    def post(f,v=(),path="/registry",**kw):return request(path,"POST",f|dict(v),**kw)
    def row():
        rows=reg.tenders.list();assert len(rows)==1;return rows[0]
    def counts():
        with sessions() as s:
            return tuple(s.scalar(select(func.count()).select_from(m)) for m in (OwnerManualTenderEvent,OwnerMutationPreimage,OwnerContractHandoff))
    create_values=dict(title="Fixture",buyer="",source="",lot_id="",law="44",reported_procedure_id="fixture-new",
        service_kind="WEB_MAINTENANCE",source_url="",reported_eis_url="",reported_etp_url="",nmc="",notes="",complaint_status="")
    assert request(auth=False)[0]==403
    c=form("CREATE")
    assert post(c,create_values,auth=False)[0]==403 and post(c,create_values,origin=False)[0]==403
    assert post(c|{"csrf":"0"*64},create_values)[0]==400
    assert post(c,create_values|{"organization_id":"sionika"})[0]==400
    code,body=post(c,create_values);assert code==200 and "Новая карточка создана".encode() in body
    d=row()["deal_id"]
    assert post(c,create_values)[0]==200 and counts()==(1,0,0)
    assert post(form("CREATE"),create_values)[0]==409 and counts()==(1,0,0)
    f=form("ADD_MISSING",rid=d);assert post(f,{"nmc":"60000","reason":"Fixture"})[0]==200
    assert row()["nmc_kopecks"]==6000000 and counts()==(2,0,0)
    n=form("ADD_MISSING",rid=d);assert post(n,{"nmc":"60000","reason":"Fixture no-op"})[0]==200
    assert post(n,{"nmc":"60000","reason":"Fixture no-op"})[0]==200 and counts()==(2,0,0)
    assert post(form("ADD_MISSING",rid=d),{"nmc":"61000"})[0]==409 and row()["nmc_kopecks"]==6000000
    edit_values=create_values|{"nmc":"61000"};edit_values.pop("law")
    c=form("EDIT",rid=d);code,body=post(c,edit_values);assert code==200 and "Защищённая копия версии 2 подтверждена".encode() in body
    assert row()["nmc_kopecks"]==6100000 and counts()==(3,1,0)
    code,body=post(n,{"nmc":"60000","reason":"Fixture no-op"});assert code==200 and "более новую версию 3".encode() in body and counts()==(3,1,0)
    with sessions() as s:
        b=s.scalar(select(OwnerMutationPreimage));assert b.snapshot["registry"]["facts"]["nmc_kopecks"]==6000000
    assert post(c,edit_values|{"nmc":"62000"})[0]==409 and row()["nmc_kopecks"]==6100000
    archive=form("ARCHIVE",rid=d)
    assert post(archive,{"reason":"Fixture","attest":""})[0]==400
    assert post(archive,{"reason":"Fixture","attest":"1"})[0]==200 and row()["archived"]
    assert post(form("RESTORE",rid=d),{"reason":"Fixture","attest":"1"})[0]==200 and not row()["archived"]
    path="/registry/analysis?"+urlencode({"deal_id":d});post_path="/registry/analysis"
    def af(op):return form(op,path=path,rid=d,field="domain.required")
    f=af("ADD_MISSING_OVERRIDE")
    vals={"state":"KNOWN","value":"true","reason":"Fixture"}
    assert post(f|{"expected_registry_revision":"999"},vals,path=post_path)[0]==400
    assert post(f,vals,path=post_path)[0]==200
    assert post(af("SET_OVERRIDE"),{"state":"KNOWN","value":"false","reason":"Fixture"},path=post_path)[0]==200
    assert post(af("CLEAR_OVERRIDE"),{"reason":"Fixture"},path=post_path)[0]==200
    assert analysis.get(d).analysis_revision==3
    assert counts()==(5,5,0)
    allowed=False
    before=counts()
    assert post(form("ADD_MISSING",rid=d),{"notes":"revoked fixture"})[0]==400 and counts()==before
    class BadReadback:
        stage_owner_ui_registry=staticmethod(owner_ui_policy.stage_owner_ui_registry)
        stage_owner_ui_analysis=staticmethod(owner_ui_policy.stage_owner_ui_analysis)
        @staticmethod
        def verify_owner_ui_readback(*args,**kwargs):raise RuntimeError("fixture lost readback")
    _,_,fault=make(BadReadback)
    changed=edit_values|{"nmc":"62000"}
    code,body=post(form("EDIT",rid=d,hclass=fault),changed,hclass=fault)
    assert code==409 and "Не повторяйте операцию вслепую".encode() in body
    assert row()["nmc_kopecks"]==6200000 and counts()==(6,6,0)
    # Fail-before-write: unavailable backup custody rolls back outer transaction.
    # The guard is a disposable fixture seam, never a production schema change.
    class BadBackup:
        @staticmethod
        def stage_owner_ui_registry(*args,**kwargs):raise PermissionError("fixture backup unavailable")
        stage_owner_ui_analysis=staticmethod(owner_ui_policy.stage_owner_ui_analysis)
        verify_owner_ui_readback=staticmethod(owner_ui_policy.verify_owner_ui_readback)
    _,_,bad=make(BadBackup);before=counts()
    assert post(form("EDIT",rid=d,hclass=bad),changed|{"nmc":"63000"},hclass=bad)[0]==400
    assert row()["nmc_kopecks"]==6200000 and counts()==before
    class FailAfterStage:
        @staticmethod
        def stage_owner_ui_registry(*args,**kwargs):
            owner_ui_policy.stage_owner_ui_registry(*args,**kwargs)
            raise PermissionError("fixture failure after staged retained bytes and domain event")
        stage_owner_ui_analysis=staticmethod(owner_ui_policy.stage_owner_ui_analysis)
        verify_owner_ui_readback=staticmethod(owner_ui_policy.verify_owner_ui_readback)
    _,_,rollback=make(FailAfterStage)
    assert post(form("EDIT",rid=d,hclass=rollback),changed|{"nmc":"63000"},hclass=rollback)[0]==400
    assert row()["nmc_kopecks"]==6200000 and counts()==before
    # Explicit prepare only: stage a real synthetic win, then prove that a
    # caller-owned consumer exception rolls back the protected prepare entirely.
    assert post(form("RECORD_SUBMITTED",rid=d),{"offer":"30000","submitted_date":"","reason":"Fixture","attest":"1"})[0]==200
    assert post(form("RECORD_OUTCOME",rid=d),{"outcome":"WON","outcome_date":"","award":"30000","reason":"Fixture","attest":"1"})[0]==200
    assert counts()[-1]==0
    consumed=[]
    def fail_prepare(session,handoff_event_id,at):
        assert session.in_transaction() and handoff_event_id
        consumed.append(handoff_event_id)
        raise PermissionError("fixture consumer stopped")
    _,_,prep=make(prepare_consumer=fail_prepare);before=counts()
    assert post(form("REQUEST_AWM_PREPARE",rid=d,hclass=prep),{"reason":"Fixture","attest":"1"},hclass=prep)[0]==400
    assert len(consumed)==1 and counts()==before and counts()[-1]==0
    return {"state":"DIRECT_OWNER_HTTP_SYNTHETIC_PASS","registry_events":counts()[0],"retained_preimages":counts()[1],"handoffs":counts()[-1]}

def main():
    from tests.test_owner_append_policy import fixture
    g=fixture.__wrapped__()
    base,svc,sessions,_=next(g)
    try:print(run(base,svc,sessions))
    finally:g.close()
if __name__=="__main__":main()
