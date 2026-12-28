"""Optional dual-catalog actual domain witness. Synthetic in-memory database only."""
from datetime import datetime,timezone
from uuid import uuid4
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
from tools.company_mc_owner_registry import FormError
from tools.company_mc_owner_analysis import *
from tools.company_mc_owner_analysis_bridge import LocalAnalysisPort
now=datetime.now(timezone.utc)
old=analysis_catalog.load_catalog()
new=analysis_catalog.load_catalog_version("1.2.0")
oldraw=analysis_catalog.CATALOG_PATH.read_bytes();newraw=analysis_catalog.CATALOG_V12_PATH.read_bytes()
oldspecs=catalog_specs(oldraw,old.sha256)
newspecs=catalog_specs(newraw,new.sha256,catalog_version="1.2.0")
assert len(oldspecs)==145 and len(newspecs)==175 and newspecs[:145]==oldspecs
try:catalog_specs(newraw,new.sha256)
except FormError:pass
else:raise AssertionError("v1.2 admitted without explicit opt-in")
engine=create_engine("sqlite+pysqlite:///:memory:")
@event.listens_for(engine,"connect")
def fk(conn,_):conn.execute("PRAGMA foreign_keys=ON")
models=(Deal,DealStatusHistory,EventRecord,OwnerManualTender,OwnerManualTenderEvent,OwnerContractHandoff,OwnerTenderAnalysis,OwnerTenderAnalysisField,OwnerTenderAnalysisEvent)
Base.metadata.create_all(engine,tables=[m.__table__ for m in models])
sessions=sessionmaker(bind=engine,expire_on_commit=False)
owner=service.OwnerPrincipal("arvectum","fixture-owner","owner");bind=OwnerBinding("arvectum",owner.actor_id,"a"*64,"Synthetic")
def port(cat,raw,**kw):
    return LocalAnalysisPort(binding=bind,principal=owner,session_factory=sessions,registry_service=service,
        analysis_service=analysis_service,analysis_schemas=analysis_schemas,catalog=cat,catalog_raw=raw,catalog_sha=cat.sha256,clock=lambda:now,**kw)
try:port(new,newraw)
except FormError:pass
else:raise AssertionError("v1.2 adapter admitted without explicit selection")
p11=port(old,oldraw);p12=port(new,newraw,catalog_version="1.2.0")
c=schemas.Command.model_validate({"operation":"CREATE","expected_revision":0,"idempotency_key":"fixture-v12",
    "create":{"title":"Synthetic 1.2","facts":{"identity":{"manual_id":"fixture-v12"},"law":"44","service_kind":"WEB_MAINTENANCE"}}})
with sessions() as s,s.begin():rid=service.apply_owner_command(s,owner,c,clock=now)["deal_id"]
card=p12.get(rid);assert card.catalog_version=="1.2.0"
values={x.field_id:x.effective for x in card.fields if x.item_id is None}
for k in ("decision.owner_place","economics.competitor_winner_price","economics.profit_estimate","economics.profit_margin_pct","decision.recommendation_reason"):
    assert values[k].state=="UNKNOWN" and values[k].value is None
assert values["decision.submitted"].state=="KNOWN" and values["decision.submitted"].value is False
assert p11.get(rid).catalog_version=="1.1.0"
html=render_card(card,p12.catalog(),b"x"*32,now,synthetic=True)
assert "Каталог 1.2.0 · 175 полей" in html and "Позиции не установлены (UNKNOWN)" in html and "ничего не отправляется автоматически" in html
q=parse_query("field0=economics.profit_estimate&op0=state&value0=UNKNOWN&sort_field=economics.profit_estimate&sort_currency=RUB",p12.catalog())
assert p12.search(q).matched_count==1
q=parse_query("field0=economics.profit_estimate&op0=lte&value0=-1+RUB",p12.catalog())
assert p12.search(q).matched_count==0
item="manual:"+str(uuid4())
rev=p12.execute(AnalysisCommand(rid,"risk_item.description",item,0,str(uuid4()),"SET_OVERRIDE","KNOWN","Synthetic risk", "Fixture owner statement",bind.owner_identity_sha256)).analysis_revision
item2="manual:"+str(uuid4())
rev=p12.execute(AnalysisCommand(rid,"clarification_item.question",item2,rev,str(uuid4()),"SET_OVERRIDE","KNOWN","Synthetic question","Fixture owner statement",bind.owner_identity_sha256)).analysis_revision
html=render_card(p12.get(rid),p12.catalog(),b"x"*32,now,synthetic=True)
assert "Synthetic risk" in html and "Synthetic question" in html and "ничего не отправляется автоматически" in html
with sessions() as s,s.begin():
    v=service.list_owner_tenders(s,owner,include_archived=True)[0]
    assert v["revision"]==1 and v["submitted"] is False and v["owner_outcome"]=="PENDING" and not v["handoffs"]
engine.dispose()
print("SYNTHETIC_DUAL_CATALOG_CONSUMER_PASS 145 exact prefix, 175 explicit opt-in, signed filters, unknown, risk/clarification, no lifecycle")
