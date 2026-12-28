"""Optional exact-domain integration witness. Synthetic in-memory DB only."""
from datetime import datetime,timezone
from urllib.parse import urlencode,urlsplit
from uuid import uuid4
import hashlib
from sqlalchemy import create_engine,event
from sqlalchemy.orm import sessionmaker
from src.modules.deal_registry.models import Deal
from src.modules.event_log.models import EventRecord
from src.modules.status_engine.models import DealStatusHistory
from src.modules.owner_manual_register.models import OwnerManualTender,OwnerManualTenderEvent,OwnerContractHandoff
from src.modules.owner_manual_register.analysis_models import OwnerTenderAnalysis,OwnerTenderAnalysisField,OwnerTenderAnalysisEvent
from src.modules.owner_manual_register import service,schemas,analysis_service,analysis_schemas,analysis_catalog
from src.shared.db.base import Base
from tools.company_mc_owner_registry_bridge import OwnerBinding
from tools.company_mc_owner_analysis import *
from tools.company_mc_owner_analysis_bridge import LocalAnalysisPort
now=datetime.now(timezone.utc)
engine=create_engine("sqlite+pysqlite:///:memory:")
@event.listens_for(engine,"connect")
def fk(conn,_):conn.execute("PRAGMA foreign_keys=ON")
models=(Deal,DealStatusHistory,EventRecord,OwnerManualTender,OwnerManualTenderEvent,OwnerContractHandoff,OwnerTenderAnalysis,OwnerTenderAnalysisField,OwnerTenderAnalysisEvent)
Base.metadata.create_all(engine,tables=[m.__table__ for m in models])
sessions=sessionmaker(bind=engine,expire_on_commit=False)
owner=service.OwnerPrincipal("arvectum","fixture-owner","owner")
other=service.OwnerPrincipal("sionika","fixture-other","owner")
bind=OwnerBinding("arvectum",owner.actor_id,"a"*64,"Синтетический контур")
cat=analysis_catalog.load_catalog();raw=analysis_catalog.CATALOG_PATH.read_bytes()
port=LocalAnalysisPort(binding=bind,principal=owner,session_factory=sessions,registry_service=service,
    analysis_service=analysis_service,analysis_schemas=analysis_schemas,catalog=cat,catalog_raw=raw,catalog_sha=cat.sha256,clock=lambda:now)
def create(key,principal,nmc=6000000):
    c=schemas.Command.model_validate({"operation":"CREATE","expected_revision":0,"idempotency_key":key,"create":{"title":"Synthetic "+key,"customer_name":"Test","facts":{"identity":{"manual_id":key},"law":"44","service_kind":"WEB_MAINTENANCE","nmc_kopecks":nmc}}})
    with sessions() as s,s.begin():return service.apply_owner_command(s,principal,c,clock=now)["deal_id"]
a=create("fixture-a",owner);b=create("fixture-b",owner);c=create("fixture-c",other)
assert len(port.catalog())==145 and port.get(a).analysis_revision==0
assert all(f.effective.state=="UNKNOWN" for f in port.get(b).fields if f.field_id in ("domain.required","hosting.responsibility"))
def edit(fid,val,rev,item=None,state="KNOWN",op="SET_OVERRIDE",key=None):
    return port.execute(AnalysisCommand(a,fid,item,rev,key or str(uuid4()),op,state if op=="SET_OVERRIDE" else None,val if op=="SET_OVERRIDE" else None,"Synthetic owner fact",bind.owner_identity_sha256))
rev=0
for field,value in (("hosting.responsibility","CONTRACTOR"),("delivery.mode","REMOTE"),("delivery.region","Москва"),("domain.required",False)):
    rev=edit(field,value,rev).analysis_revision
q=parse_query("quick.hosting.responsibility=CONTRACTOR&quick.delivery.mode=REMOTE&quick.delivery.region=Москва",port.catalog());page=port.search(q)
assert [x.deal_id for x in page.rows]==[a] and page.matched_count==1
q=parse_query("field0=domain.required&op0=eq&value0=false",port.catalog());assert [x.deal_id for x in port.search(q).rows]==[a]
q=parse_query("field0=domain.required&op0=state&value0=UNKNOWN",port.catalog());assert [x.deal_id for x in port.search(q).rows]==[b]
# Source state and owner edit stay separate; clear returns unknown rather than false.
rev=edit("domain.required",None,rev,op="CLEAR_OVERRIDE").analysis_revision
assert next(f.effective.state for f in port.get(a).fields if f.field_id=="domain.required")=="UNKNOWN"
# Separate repeat positions; two predicates must bind same ID.
i="manual:"+str(uuid4());j="manual:"+str(uuid4())
rev=edit("cost_item.category","HOSTING",rev,i).analysis_revision
rev=edit("cost_item.amount",{"minor":10000,"currency":"RUB"},rev,i).analysis_revision
rev=edit("cost_item.category","DOMAIN",rev,j).analysis_revision
rev=edit("cost_item.amount",{"minor":50000,"currency":"RUB"},rev,j).analysis_revision
q=parse_query("field0=cost_item.category&op0=eq&value0=HOSTING&field1=cost_item.amount&op1=gte&value1=400 RUB",port.catalog());assert not port.search(q).rows
q=parse_query("field0=cost_item.category&op0=eq&value0=HOSTING&field1=cost_item.amount&op1=gte&value1=100 RUB",port.catalog());assert [x.deal_id for x in port.search(q).rows]==[a]
rev=edit("cost_item.responsibility","CUSTOMER",rev,i).analysis_revision
rev=edit("cost_item.responsibility","CONTRACTOR",rev,j).analysis_revision
q=parse_query("quick.hosting_payer=CONTRACTOR",port.catalog());assert not port.search(q).rows # management != payer, different item no match
rev=edit("cost_item.responsibility","CONTRACTOR",rev,i).analysis_revision
q=parse_query("quick.hosting_payer=CONTRACTOR&quick.delivery.mode=REMOTE&quick.delivery.region=Москва",port.catalog());assert [x.deal_id for x in port.search(q).rows]==[a]
h=render_card(port.get(a),port.catalog(),b"x"*32,now,synthetic=True)
assert "Добавить позицию" in h and "Ручная запись" in h and "Позиция 2" in h
with sessions() as s,s.begin():
    rows=service.list_owner_tenders(s,owner,include_archived=True)
    assert len(rows)==2 and all(r["revision"]==1 and r["submitted"] is False and r["owner_outcome"]=="PENDING" and not r["handoffs"] for r in rows)
assert c not in [x.deal_id for x in port.search(parse_query("",port.catalog())).rows]
# More than one page, known money sorted over the FULL filtered cohort, unknown last.
newids=[create("sort-fixture-"+str(i),owner,10000*(44-i)) for i in range(43)]
unknown=create("sort-unknown-fixture",owner,None)
sort=parse_query("sort_field=economics.nmc&sort_direction=desc&sort_currency=RUB",port.catalog())
first=port.search(sort);assert first.matched_count==46 and len(first.rows)==40 and first.next_after_deal_id
nextq=parse_query(urlsplit(query_url(sort,first.next_after_deal_id)).query,port.catalog())
second=port.search(nextq);assert second.matched_count==6 and len(second.rows)==6 and not second.next_after_deal_id
ordered=[x.deal_id for x in first.rows+second.rows]
assert len(set(ordered))==46 and ordered[-1]==unknown and c not in ordered
assert ordered[:2]==sorted((a,b)) and ordered[2:-1]==newids
asc=port.search(parse_query("sort_field=economics.nmc&sort_currency=RUB",port.catalog()))
assert [x.deal_id for x in asc.rows]==list(reversed(newids))[:40]
try:port.search(parse_query("sort_field=economics.nmc&sort_currency=RUB&after=missing-fixture",port.catalog()))
except RegistryConflict:pass
else:raise AssertionError("stale sort cursor accepted")
engine.dispose()
print("SYNTHETIC_DOMAIN_UI_PASS catalog",len(port.catalog()),cat.sha256,"owner filter/false-unknown/clear/same-item/revision/isolation/full-cohort-sort 46 across 2 pages, unknown-last, stale cursor rejected")
