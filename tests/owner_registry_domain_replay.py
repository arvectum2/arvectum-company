"""Native synthetic integration exact TA+AWM APIs. SQLite and AWM MemoryRepository only."""
from datetime import datetime,timezone
from contextlib import nullcontext
from sqlalchemy import create_engine,event,select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import IntegrityError
from src.shared.db.base import Base
from src.modules.deal_registry.models import Deal
from src.modules.event_log.models import EventRecord
from src.modules.status_engine.models import DealStatusHistory
from src.modules.owner_manual_register.models import OwnerManualTender,OwnerManualTenderEvent,OwnerContractHandoff
from src.modules.owner_manual_register import service as ta
from src.modules.owner_manual_register.schemas import Command
from src.modules.owner_manual_register.handoff import ContractWriterPrincipal,DraftReceipt,consume_prepare
from ops.continuity import contract_master as awm
from tools.company_mc_owner_registry import RegistryCommand,FormError,RegistryConflict,render_registry
from tools.company_mc_owner_registry_bridge import OwnerBinding,LocalTenderPort,LocalContractPort,OwnerRegistryBridge

now=datetime(2026,12,27,12,tzinfo=timezone.utc);clock=lambda:now
engine=create_engine("sqlite+pysqlite:///:memory:")
@event.listens_for(engine,"connect")
def fk(connection,_):connection.execute("PRAGMA foreign_keys=ON")
Base.metadata.create_all(engine,tables=[m.__table__ for m in (Deal,DealStatusHistory,EventRecord,OwnerManualTender,OwnerManualTenderEvent,OwnerContractHandoff)])
sessions=sessionmaker(bind=engine)
owner=OwnerBinding("arvectum","fixture-owner","a"*64,"Тест")
tp=LocalTenderPort(owner,ta.OwnerPrincipal("arvectum","fixture-owner","owner"),sessions,ta,Command,clock,(IntegrityError,))
repo=awm.MemoryRepository();cp=LocalContractPort(owner,lambda:nullcontext(repo),awm,clock);bridge=OwnerRegistryBridge(owner,tp,cp)
def cmd(op,values,rid=None,rev=0,key="1"*32,entity="tender",binding=owner):
 return RegistryCommand(entity,op,rid,rev,key,values,binding.owner_identity_sha256,now.isoformat())
def sv(**kw):return dict(title="Fixture tender",buyer="",law="44",source="Manual source",lot_id="L1",source_url=None,reported_eis_url="https://example.invalid/eis",reported_etp_url="https://example.invalid/etp",reported_procedure_id="Fixture",service_kind="WEB_MAINTENANCE",nmc_kopecks=None,complaint_status="Fixture complaint",notes="Fixture note")|kw
r=bridge.execute(cmd("CREATE",sv()));rid=r.record_id
assert bridge.execute(cmd("CREATE",sv())).record_id==rid
row=bridge.snapshot().tenders[0]
assert row.reported_procedure_id=="Fixture" and row.native_id=="" and row.source=="Manual source" and row.lot_id=="L1" and row.reported_eis_url and row.reported_etp_url and row.complaint_status=="Fixture complaint"
r=bridge.execute(cmd("RECORD_SUBMITTED",dict(submitted=True,offer_kopecks=None,submitted_date=None,reason="Fixture owner",attest=True),rid,1,"2"*32))
assert bridge.snapshot().tenders[0].submitted and bridge.snapshot().tenders[0].submitted_date is None
r=bridge.execute(cmd("RECORD_OUTCOME",dict(outcome="WON",award_kopecks=5500000,outcome_date=None,reason="Fixture owner",attest=True),rid,2,"3"*32))
assert not bridge.snapshot().contracts and bridge.snapshot().tenders[0].handoff_state=="NOT_REQUESTED"
p=cmd("REQUEST_AWM_PREPARE",dict(reason="Fixture owner explicit request",attest=True),rid,3,"4"*32)
r=bridge.execute(p);assert bridge.execute(p)==r and bridge.snapshot().tenders[0].handoff_state=="PENDING"
assert not bridge.snapshot().contracts
try:bridge.execute(cmd("REQUEST_AWM_PREPARE",dict(reason="Different",attest=True),rid,4,"5"*32))
except RegistryConflict:pass
else:raise AssertionError("duplicate separate intent")
with sessions() as session:
 h=session.scalar(select(OwnerContractHandoff));hid=h.handoff_event_id;assert h.state=="PENDING"
# Separate fixture-only contract writer. Actual same-PG transaction checked by A44.
def writer(session,payload,principal,at):
 intent=awm.WonIntent(**payload)
 row=awm.accept_won(repo,intent=intent,actor=principal.actor_id,reason="Fixture handoff",key=payload["handoff_event_id"],at=at)
 return DraftReceipt(row.contract_id,row.organization_id,row.deal_id,row.handoff_event_id,row.owner_outcome_revision,row.revision,row.contract_state,row.business_phase)
with sessions() as session:
 with session.begin():
  ack=consume_prepare(session,ContractWriterPrincipal("arvectum","fixture-writer","awm_contract_writer"),hid,writer,clock=now)
snap=bridge.snapshot();assert len(snap.contracts)==1 and snap.tenders[0].handoff_state=="CREATED" and snap.tenders[0].handoff_contract_id==ack.contract_id and snap.contracts[0].phase=="PREPARATION"
assert len(snap.tenders[0].history)==4
# Contract owner manual record, zero accepted by AWM, unknown signature date, phase independent.
x=cmd("CREATE",dict(title="Fixture manual contract",customer="",number="",amount_kopecks=0,start_date=None,end_date=None,signed_date=None,notes="Fixture"),key="6"*32,entity="contract")
r=bridge.execute(x);cid=r.record_id;assert bridge.execute(x)==r
r=bridge.execute(cmd("RECORD_SIGNATURE",dict(signed_state="SIGNED",signed_date=None,reason="Fixture owner",attest=True),cid,1,"7"*32,"contract"))
r=bridge.execute(cmd("RECORD_PHASE",dict(phase="AWAIT_EXECUTION",reason="Fixture",attest=True),cid,2,"8"*32,"contract"))
r=bridge.execute(cmd("ARCHIVE",dict(reason="Fixture",attest=True),cid,3,"9"*32,"contract"))
r=bridge.execute(cmd("RESTORE",dict(reason="Fixture",attest=True),cid,4,"0"*32,"contract"))
actual=repo.get("arvectum",cid);assert actual.contract_state=="SIGNED" and actual.contract_date is None and actual.business_phase=="AWAIT_EXECUTION" and actual.attestation=="OWNER_RECORDED"
# Another company cannot see or prepare Arvectum records.
other=OwnerBinding("sionika","fixture-other","b"*64,"Тест 2")
t2=LocalTenderPort(other,ta.OwnerPrincipal("sionika","fixture-other","owner"),sessions,ta,Command,clock,(IntegrityError,))
b2=OwnerRegistryBridge(other,t2);assert not b2.snapshot().tenders and not b2.snapshot().contract_writable
try:bridge.execute(cmd("ARCHIVE",dict(reason="Fixture",attest=True),rid,4,"a"*32,binding=other))
except FormError:pass
else:raise AssertionError("wrong owner accepted")
html=render_registry(bridge.snapshot(),b"x"*32,now);assert "Открыть подготовку договора" in html and "История изменений" in html
# Historic owner statement is not an actual outcome or AWM preparation.
legacy={"operation":"CREATE","expected_revision":0,"idempotency_key":"legacy-fixture","create":{"title":"Fixture historical","customer_name":None,"facts":{"identity":{"manual_id":"legacy-fixture"},"law":"UNKNOWN","service_kind":"WEB_MAINTENANCE","legacy_origin":{"snapshot_sha256":"a"*64,"sheet_key":"fixture","row_number":2},"reported_contract_state":"EXECUTION","reported_contract_kopecks":12345,"reported_etp_url":"https://example.invalid/legacy","reported_eis_url":None,"complaint_status":"Fixture statement","notes":"History"},"request_awm_prepare":False}}
lv=tp.command(legacy);assert lv["owner_outcome"]=="PENDING" and not lv["submitted"] and not lv["handoffs"]
ls=next(x for x in bridge.snapshot().tenders if x.deal_id==lv["deal_id"])
assert ls.reported_contract_state=="EXECUTION" and ls.reported_contract_kopecks==12345 and not ls.awm_preparation_allowed and ls.handoff_state=="NOT_REQUESTED" and ls.reported_etp_url
assert "Историческая отметка владельца о договоре".encode() in render_registry(bridge.snapshot(),b"x"*32,now).encode()
# Production-shaped injected internal consumer: same SQLAlchemy transaction,
# fixture AWM MemoryRepository is intentionally not proof of joint PG atomicity.
from tools.company_mc_owner_registry_bridge import compose_postgres_owner_registry
from src.modules.owner_manual_register import handoff as handoff_module
from ops.continuity.contract_master_pg import PostgresRepository
calls=[]
def consumer(session,hid,at):
    calls.append(hid)
    return consume_prepare(session,ContractWriterPrincipal("arvectum","fixture-writer","awm_contract_writer"),hid,writer,clock=at)
sync=LocalTenderPort(owner,ta.OwnerPrincipal("arvectum","fixture-owner","owner"),sessions,ta,Command,clock,(IntegrityError,),consumer)
sync_bridge=OwnerRegistryBridge(owner,sync,cp)
def new_won(b,base):
    r=b.execute(cmd("CREATE",sv(reported_procedure_id="Fixture"+base),key=base+"1"));rid2=r.record_id
    r=b.execute(cmd("RECORD_SUBMITTED",dict(submitted=True,offer_kopecks=None,submitted_date=None,reason="Fixture",attest=True),rid2,1,base+"2"))
    r=b.execute(cmd("RECORD_OUTCOME",dict(outcome="WON",award_kopecks=None,outcome_date=None,reason="Fixture",attest=True),rid2,2,base+"3"))
    return rid2
rid2=new_won(sync_bridge,"sync")
assert calls==[] and next(x for x in sync_bridge.snapshot().tenders if x.deal_id==rid2).handoff_state=="NOT_REQUESTED"
req=cmd("REQUEST_AWM_PREPARE",dict(reason="Fixture click",attest=True),rid2,3,"sync4")
first=sync_bridge.execute(req);again=sync_bridge.execute(req);assert first==again and len(set(calls))==1
assert next(x for x in sync_bridge.snapshot().tenders if x.deal_id==rid2).handoff_state=="CREATED"
# If internal preparation fails before writing draft, explicit request rolls
# back; the prior committed WON remains and no intent is admitted.
def fail(session,hid,at):raise RuntimeError("fixture failed")
bad=LocalTenderPort(owner,ta.OwnerPrincipal("arvectum","fixture-owner","owner"),sessions,ta,Command,clock,(IntegrityError,),fail)
bad_bridge=OwnerRegistryBridge(owner,bad,cp);rid3=new_won(bad_bridge,"bad")
try:bad_bridge.execute(cmd("REQUEST_AWM_PREPARE",dict(reason="Fixture failure",attest=True),rid3,3,"bad4"))
except RuntimeError:pass
else:raise AssertionError("failed draft treated as success")
row=next(x for x in bad_bridge.snapshot().tenders if x.deal_id==rid3);assert row.revision==3 and row.outcome=="WON" and row.handoff_state=="NOT_REQUESTED"
# Pure production composition must not open a connection during construction.
def no_connect():raise AssertionError("constructor opened DB")
c=compose_postgres_owner_registry(binding=owner,principal=ta.OwnerPrincipal("arvectum","fixture-owner","owner"),
 session_factory=no_connect,ta_service=ta,command_model=Command,clock=clock,conflict_errors=(IntegrityError,),
 awm_domain=awm,awm_repository=PostgresRepository,handoff_module=handoff_module,writer_principal=ContractWriterPrincipal("arvectum","fixture-writer","awm_contract_writer"))
assert type(c) is OwnerRegistryBridge
# Four synthetic legacy contracts via the actual immutable import planner.
from ops.continuity import contract_master_legacy as legacy_model
from ops.owned_site import contract_master_projection as project,contract_master_publish as publisher,contract_business_snapshot as snapshot_reader
import tempfile,pathlib,hashlib,json
customers=[dict(id=f"fixture{i}/main",name=f"Fixture legacy {i}",contract_state="signed",total_kopecks=None,monthly_kopecks=None,period_start=None,period_end=None,next="Fixture",access="Unknown",obligations=[],payment_state="unknown") for i in range(4)]
raw=json.dumps({"scope":"Fixture only","as_of":"2026-12-15","customers":customers}).encode()
lp=legacy_model.plan(raw,expected_sha256=hashlib.sha256(raw).hexdigest(),organization_id="arvectum",at=now)
for record in legacy_model.commands(lp,actor="fixture-owner",reason="Fixture import",at=now):repo.apply(**record)
link=awm.link_unlinked(repo,organization_id="arvectum",contract_id=lp.rows[0].contract_id,expected_revision=1,deal_id=rid3,
 attestation_sha256="f"*64,actor="fixture-owner",reason="Fixture exact link",key="fixture-link",at=now)
assert link.deal_id==rid3
html=render_registry(bridge.snapshot(),b"x"*32,now)
assert html.count("Перенос прежней записи")==4 and html.count("Подтверждённая связь с закупкой")==1
tech=tuple((c["id"],c["name"]) for c in customers)
bindings=project.legacy_bindings(repo.list("arvectum",include_archived=True),organization_id="arvectum",technical_customers=tech)
pin=publisher.binding_pin("arvectum",tech,bindings)
with tempfile.TemporaryDirectory() as tmp:
    path=pathlib.Path(tmp).resolve()
    def publish(binding):
        assert binding==owner
        return publisher.publish_committed(repo,path,organization_id="arvectum",technical_customers=tech,current_bindings=bindings,expected_binding_sha256=pin,clock=clock)
    publishing=OwnerRegistryBridge(owner,tp,cp,publish)
    r=publishing.execute(cmd("EDIT",dict(title="Fixture manual contract",customer="",number="",amount_kopecks=0,start_date=None,end_date=None,signed_date=None,notes="Fixture edited"),cid,5,"pub-edit","contract"))
    assert r.revision==6 and publishing.snapshot().projection_notice is None
    view=snapshot_reader.read(path,organization_id="arvectum",binding_sha256=pin,technical_ids=[x[0] for x in tech],now=now,max_age_seconds=60)
    assert view.state=="CURRENT" and len(json.loads(view.raw_projection)["customers"])==4
engine.dispose();print("EXACT admitted TA + AWM/publisher + AMC bridge native synthetic PASS: explicit WON/prepare idempotency, scoped ACK+real draft, nullable signed/date, archive/restore/history/org isolation; SQLite+memory only")
