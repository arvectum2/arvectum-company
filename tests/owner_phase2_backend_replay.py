"""Optional cross-repository synthetic replay.

Run with approved exact TA source on PYTHONPATH and installed SQLAlchemy/Pydantic.
No environment DSN is read; isolated in-memory sqlite only.
"""
from datetime import datetime,timezone
from urllib.parse import urlencode
from sqlalchemy import create_engine,select,func
from sqlalchemy.orm import sessionmaker
from src.shared.db.base import Base
from src.modules.deal_registry.models import Deal
from src.modules.status_engine.models import DealStatusHistory
from src.modules.event_log.models import EventRecord
from src.modules.owner_manual_register import service,schemas,analysis_service,analysis_schemas
from src.modules.owner_manual_register.analysis_catalog import load_catalog_version,CATALOG_V12_PATH
from src.modules.owner_manual_register.models import OwnerManualTender,OwnerManualTenderEvent,OwnerContractHandoff
from src.modules.owner_manual_register.analysis_models import OwnerTenderAnalysis,OwnerTenderAnalysisField,OwnerTenderAnalysisEvent
from tools import company_mc_owner_registry as R
from tools import company_mc_owner_analysis as A
from tools.company_mc_owner_registry_bridge import OwnerBinding,OwnerRegistryBridge,LocalTenderPort
from tools.company_mc_owner_analysis_bridge import LocalAnalysisPort

def main():
    now=datetime(2026,12,28,10,tzinfo=timezone.utc)
    clock=lambda:now
    key=b'x'*32;owner_hash='a'*64
    binding=OwnerBinding("arvectum","fixture-owner",owner_hash,"Fixture")
    principal=service.OwnerPrincipal("arvectum","fixture-owner","owner")
    engine=create_engine("sqlite+pysqlite:///:memory:")
    try:
        Base.metadata.create_all(engine,tables=[m.__table__ for m in (Deal,DealStatusHistory,EventRecord,OwnerManualTender,
            OwnerManualTenderEvent,OwnerContractHandoff,OwnerTenderAnalysis,OwnerTenderAnalysisField,OwnerTenderAnalysisEvent)])
        sessions=sessionmaker(bind=engine,expire_on_commit=False)
        port=LocalTenderPort(binding,principal,sessions,service,schemas.Command,clock)
        registry=OwnerRegistryBridge(binding,port,ranking_enabled=True)
        new=port.command({"operation":"CREATE","expected_revision":0,"idempotency_key":"fixture-create",
            "create":{"title":"Fixture","facts":{"identity":{"manual_id":"fixture-manual"},"law":"44","service_kind":"WEB_MAINTENANCE"}}})
        deal=new["deal_id"]
        catalog=load_catalog_version("1.2.0")
        ap=LocalAnalysisPort(binding=binding,principal=principal,session_factory=sessions,registry_service=service,
            analysis_service=analysis_service,analysis_schemas=analysis_schemas,catalog=catalog,
            catalog_raw=CATALOG_V12_PATH.read_bytes(),catalog_sha=catalog.sha256,catalog_version="1.2.0",clock=clock)
        def read():
            return {f.field_id:f for f in ap.get(deal).fields}
        assert len(ap.catalog())==175
        assert read()["decision.owner_place"].effective.state=="UNKNOWN"
        def issue(action,revision,fields):
            form=R.issue(key,"tender",action,deal,revision,now)
            cmd=R.parse_command(urlencode(form|fields).encode(),key,owner_hash,now,ranking_enabled=True)
            return cmd
        fields={"reason":"Fixture owner attestation","attest":"1"}
        c=issue("RECORD_SUBMITTED",1,fields|{"offer":"30000","submitted_date":"2026-12-15"})
        assert registry.execute(c).revision==2
        rank=issue("RECORD_OWNER_PLACE",2,fields|{"ranking_value":"2","evidence_stage":"PUBLISHED_RANKING",
            "evidence_reference":"https://example.invalid/protocol","evidence_revision":"rev-a","evidence_date":"2026-12-27","evidence_at":""})
        assert registry.execute(rank).revision==3
        assert registry.execute(rank).revision==3
        try:registry.execute(issue("RECORD_OWNER_PLACE",2,fields|{"ranking_value":"1","evidence_stage":"PUBLISHED_RANKING",
            "evidence_reference":"https://example.invalid/protocol","evidence_revision":"rev-a","evidence_date":"2026-12-27","evidence_at":""}))
        except R.RegistryConflict:pass
        else:raise AssertionError("stale revision accepted")
        price=issue("RECORD_COMPETITOR_WINNER_PRICE",3,fields|{"ranking_value":"18000.50","evidence_stage":"FINAL_PROTOCOL",
            "evidence_reference":"https://example.invalid/final","evidence_revision":"rev-b","evidence_date":"","evidence_at":"2026-12-28T08:00:00+03:00"})
        assert registry.execute(price).revision==4
        projection=read()
        f=projection["decision.owner_place"]
        assert f.effective.value==2 and f.effective.as_of_utc is None and f.canonical_evidence["result_date"]=="2026-12-27"
        assert f.canonical_evidence["reported_source_revision"]=="rev-a" and f.effective.source_revision is None
        f=projection["economics.competitor_winner_price"]
        assert f.effective.value=={"minor":1800050,"currency":"RUB"} and datetime.fromisoformat(f.effective.as_of_utc)==datetime(2026,12,28,5,tzinfo=timezone.utc)
        assert f.effective.verification=="UNVERIFIED" and f.effective.review_required
        assert projection["economics.award"].effective.state=="UNKNOWN"
        assert projection["decision.owner_outcome"].effective.value=="PENDING"
        h=R.render_registry(registry.snapshot(),key,now,analysis_enabled=True)
        a=A.render_card(ap.get(deal),ap.catalog(),key,now)
        assert "Место участника: 2" in h and "Цена победителя / конкурента: 18000.50 ₽" in h
        for html in (h,a):
            assert "Со слов владельца, независимо не проверено" in html and "дата 2026-12-27 (время не указано)" in html
            assert "rev-a" in html and "rev-b" in html
        assert "Факт из реестра владельца" not in A.field_detail(next(s for s in ap.catalog() if s.field_id=="decision.owner_place"),
            projection["decision.owner_place"],ap.get(deal),key,now)
        clear=issue("CLEAR_COMPETITOR_WINNER_PRICE",4,fields)
        assert registry.execute(clear).revision==5
        after=read()
        assert after["economics.competitor_winner_price"].effective.state=="UNKNOWN"
        assert after["decision.owner_place"].effective.value==2
        assert after["economics.award"].effective.state=="UNKNOWN"
        assert after["decision.owner_outcome"].effective.value=="PENDING"
        with sessions() as s:
            assert s.scalar(select(func.count()).select_from(OwnerContractHandoff))==0
            assert s.scalar(select(func.count()).select_from(OwnerTenderAnalysisEvent))==0
            assert s.scalar(select(func.count()).select_from(OwnerManualTenderEvent))==5
        print("PHASE2_SYNTHETIC_BACKEND_REPLAY_PASS 175_FIELDS 5_EVENTS 0_HANDOFFS 0_ANALYSIS_WRITES")
    finally:engine.dispose()
if __name__=="__main__":main()
