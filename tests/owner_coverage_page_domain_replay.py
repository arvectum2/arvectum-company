"""Optional exact TA domain integration: disposable in-memory SQLite, no configured DB."""
from types import SimpleNamespace
import pytest
from src.modules.owner_manual_register import analysis_service,analysis_schemas,coverage_service,coverage_query,service
from src.modules.owner_manual_register.coverage_models import OwnerCoverageReceipt
from src.modules.owner_manual_register.analysis_models import OwnerTenderAnalysisEvent
from tests.test_owner_chat_service import NOW,CAT,count,fixture as chat_fixture
from tests.test_owner_coverage_stream import OWNER,stream
from tests.test_owner_analysis_coverage import REF
from tools.company_mc_owner_registry_bridge import OwnerBinding
from tools.company_mc_owner_registry import RegistryConflict
from tools.company_mc_owner_analysis_bridge import CoverageReadDomain,LocalAnalysisPort
from tools.company_mc_owner_analysis import parse_query,render_card

def test_actual_coverage_page_revocation(stream):
    base,sessions,deal,receipts,flags,current,command,write=stream
    write(command())
    before=current();assert before["coverage_revision"]==1
    binding=OwnerBinding("arvectum",OWNER.actor_id,"a"*64,"Synthetic")
    callbacks={"resolve_review":lambda o,t,h,n:receipts[h],
        "verify_receipt":lambda r:receipts.get(r.receipt_sha256)==r,
        "qualify_refs":lambda t,rev,refs:refs==(REF,),
        "source_current":lambda *_:flags["source"]}
    made=[]
    def port(query_module):
        def factory(session,owner,now):
            assert owner is OWNER and now==NOW and session.in_transaction()
            made.append(session)
            def get(se,*args,**kw):
                assert se is session;return coverage_service.get_analysis_with_coverage(se,*args,**kw)
            def search(se,*args,**kw):
                assert se is session;return query_module.search_analysis_with_coverage(se,*args,**kw)
            return CoverageReadDomain(SimpleNamespace(get_analysis_with_coverage=get),
                SimpleNamespace(CoverageFilterQuery=query_module.CoverageFilterQuery,coverage_view_sha256=query_module.coverage_view_sha256,search_analysis_with_coverage=search),**callbacks)
        return LocalAnalysisPort(binding=binding,principal=OWNER,session_factory=sessions,registry_service=service,
            analysis_service=analysis_service,analysis_schemas=analysis_schemas,catalog=base.catalog,catalog_raw=CAT,
            catalog_sha=base.catalog.sha256,catalog_version=base.catalog.version,clock=lambda:NOW,
            protected_mutations_required=True,coverage_enabled=True,coverage_read_factory=factory)
    ordinary=port(coverage_query)
    q=parse_query("field0=domain.required&op0=coverage&value0=REVIEWED_NOT_FOUND&field1=domain.required&op1=state&value1=UNKNOWN",ordinary.catalog(),coverage_enabled=True)
    page=ordinary.search(q)
    assert len(made)==1
    assert page.matched_count==1 and page.rows[0].deal_id==deal and page.rows[0].coverage_revision==1
    assert "В проверенной документации не найдено" in render_card(page.rows[0],ordinary.catalog(),b"x"*32,NOW,view="REVIEWED_NOT_FOUND")
    def revoked_after_search(*args,**kwargs):
        r=coverage_query.search_analysis_with_coverage(*args,**kwargs)
        assert r["matched_count"]==1 and r["rows"][0]["coverage_revision"]==1
        flags["source"]=False
        return r
    prox=SimpleNamespace(CoverageFilterQuery=coverage_query.CoverageFilterQuery,
         coverage_view_sha256=coverage_query.coverage_view_sha256,search_analysis_with_coverage=revoked_after_search)
    with pytest.raises(RegistryConflict,match="проверки документации изменились"):
        port(prox).search(q)
    assert len(made)==2 and made[0] is not made[1]
    after=current()
    assert all(before[k]==after[k] for k in ("registry_revision","analysis_revision","coverage_revision"))
    assert next(f for f in after["fields"] if f["field_id"]=="domain.required")["coverage"]["state"]=="UNRECORDED"
    assert count(sessions,OwnerCoverageReceipt)==1 and count(sessions,OwnerTenderAnalysisEvent)==0
