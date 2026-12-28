"""Synthetic server-injected coverage read domain; no configured database."""
from contextlib import nullcontext
import hashlib,json
from datetime import datetime,timezone
from types import SimpleNamespace
from unittest import TestCase,main
from unittest.mock import patch
from tools import company_mc_owner_analysis as A
from tools import company_mc_owner_analysis_bridge as B
from tools.company_mc_owner_registry import FormError,RegistryConflict
from tools.company_mc_owner_registry_bridge import OwnerBinding

NOW=datetime(2026,1,1,tzinfo=timezone.utc)
SPEC=(A.FieldSpec("scope.condition","Условие","Требования","TEXT",True),)
PIN="a"*64
RID="fixture-coverage-reader"
PROOF={"state":"UNRECORDED","source_traceability":"UNRECORDED","legal_current_status":"UNVERIFIED","owner_review":"UNRECORDED"}
COV={"state":"UNRECORDED","source_revision":None,"reviewed_at_utc":None,"scope":"NONE","evidence_refs":[],"condition_summary":None}
ROW={"deal_id":RID,"title":"Synthetic","customer_name":"Fixture","revision":1,"archived":False}
class Query:
    @classmethod
    def model_validate(cls,payload):
        return (cls,payload)
class BaseQuery(Query):pass
class CoveredQuery(Query):pass
class Session:
    def __enter__(self):return self
    def __exit__(self,*_):pass
    def begin(self):return nullcontext()
class Domain:
    def __init__(self):
        self.rev=3;self.key_rev=3;self.calls=[];self.bad=None;self.revoke=False;self.source_admitted=True
        self.cb=lambda *a:False
        self.binding=OwnerBinding("arvectum","synthetic-owner","b"*64,"Fixture")
        self.owner=SimpleNamespace(organization_id="arvectum",actor_id="synthetic-owner",role="owner")
    def snapshot(self,covered):
        row={"field_id":"scope.condition","item_id":None,"extracted":[],"owner_override":None,
             "effective":{"state":"UNKNOWN","value":None}}
        result={"deal_id":RID,"registry_revision":1,"analysis_revision":0,"catalog_version":"1.1.0","catalog_sha256":PIN,"fields":[row]}
        if covered:
            row.update(coverage=COV.copy(),provenance=PROOF.copy())
            if self.source_admitted:
                row["coverage"].update(state="REVIEWED_NOT_FOUND",scope="QUALIFIED_DOCUMENT_PACKET",source_revision=PIN,reviewed_at_utc=NOW.isoformat(),evidence_refs=[{"kind":"SOURCE_DOCUMENT","ref_id":"fixture","artifact_sha256":"f"*64,"locator":"p.1","source_revision":PIN}])
                row["provenance"].update(state="SOURCE_LINKED_UNCLASSIFIED",source_traceability="BOUND")
            result.update(coverage_revision=self.rev,coverage_receipts=self.rev+1)
            if self.bad=="missing_summary":row["coverage"].pop("condition_summary")
            if self.bad=="missing_revision":result.pop("coverage_revision")
        return result
    @staticmethod
    def view_digest(snapshot):
        return hashlib.sha256(json.dumps(snapshot["fields"],sort_keys=True,separators=(",",":")).encode()).hexdigest()
    def read(self,session,owner,rid,*,catalog,now=None,**callbacks):
        assert owner is self.owner and rid==RID
        covered=now is not None
        if covered:assert now==NOW and set(callbacks)=={"resolve_review","verify_receipt","qualify_refs","source_current"} and all(v is self.cb for v in callbacks.values())
        self.calls.append(("get",covered));return self.snapshot(covered)
    def search(self,session,owner,q,*,catalog,now=None,**callbacks):
        assert owner is self.owner
        covered=now is not None
        assert q[0] is (CoveredQuery if covered else BaseQuery)
        if covered:assert now==NOW and all(v is self.cb for v in callbacks.values())
        key={"deal_id":RID,"registry_revision":1,"analysis_revision":0}
        if covered:
            key["coverage_revision"]=self.key_rev
            key["coverage_view_sha256"]=self.view_digest(self.snapshot(True))
            if self.revoke:self.source_admitted=False
        self.calls.append(("search",covered,q[1]))
        return {"catalog_sha256":PIN,"catalog_version":"1.1.0","rows":[key],"matched_count":1,"next_after_deal_id":None}
    def port(self,enabled=False,include_reader=False,reader_factory=None):
        domain=SimpleNamespace(get_analysis=self.read,search_analysis=self.search,apply_analysis_command=lambda *a,**kw:None)
        registry=SimpleNamespace(list_owner_tenders=lambda session,owner,include_archived:[ROW],RegisterConflict=RegistryConflict)
        reader=B.CoverageReadDomain(SimpleNamespace(get_analysis_with_coverage=self.read),SimpleNamespace(search_analysis_with_coverage=self.search,CoverageFilterQuery=CoveredQuery,coverage_view_sha256=self.view_digest),self.cb,self.cb,self.cb,self.cb) if include_reader else None
        with patch.object(B,"catalog_specs",return_value=SPEC):
            return B.LocalAnalysisPort(binding=self.binding,principal=self.owner,session_factory=Session,registry_service=registry,
               analysis_service=domain,analysis_schemas=SimpleNamespace(FilterQuery=BaseQuery),catalog=SimpleNamespace(sha256=PIN,version="1.1.0"),
               catalog_raw=b'{"catalog_version":"1.1.0"}',catalog_sha=PIN,clock=lambda:NOW,protected_mutations_required=True,
               coverage_enabled=enabled,coverage_read_domain=reader,coverage_read_factory=reader_factory)
class CoverageReaderTests(TestCase):
    def test_feature_requires_exact_reader(self):
        d=Domain()
        with self.assertRaises(FormError):d.port(True,False)
        with self.assertRaises(FormError):d.port(False,True)
        p=d.port()
        self.assertIsNone(p.get(RID).coverage_revision)
        self.assertEqual(d.calls,[("get",False)])
        q=A.parse_query("field0=scope.condition&op0=coverage&value0=UNRECORDED",SPEC,coverage_enabled=True)
        with self.assertRaises(FormError):p.search(q)
        with self.assertRaises(FormError):B.CoverageReadDomain({}, {},d.cb,d.cb,d.cb,d.cb)
    def test_actual_typed_query_and_page_revision(self):
        d=Domain();p=d.port(True,True)
        q=A.parse_query("field0=scope.condition&op0=coverage&value0=UNRECORDED",SPEC,coverage_enabled=True)
        card=p.get(RID);self.assertEqual((card.coverage_revision,card.coverage_receipts),(3,4))
        page=p.search(q);self.assertEqual(page.matched_count,1);self.assertEqual(page.rows[0].coverage_revision,3)
        self.assertEqual(d.calls[1][2]["criteria"],[{"field_id":"scope.condition","operator":"COVERAGE","value":"UNRECORDED","include_inferred":False,"unit":None}])
        d.key_rev=2
        with self.assertRaises(RegistryConflict):p.search(q)
        d.key_rev=True
        with self.assertRaises(RegistryConflict):p.search(q)
        for bad in ("missing_summary","missing_revision"):
            d.bad=bad
            with self.assertRaises(FormError):p.get(RID)
    def test_request_scoped_reader_one_session_and_clock(self):
        d=Domain();made=[]
        def reader_factory(session,owner,now):
            self.assertIsInstance(session,Session);self.assertIs(owner,d.owner);self.assertEqual(now,NOW)
            made.append(session)
            def checked_get(se,*args,**kw):
                self.assertIs(se,session);return d.read(se,*args,**kw)
            def checked_search(se,*args,**kw):
                self.assertIs(se,session);return d.search(se,*args,**kw)
            return B.CoverageReadDomain(SimpleNamespace(get_analysis_with_coverage=checked_get),SimpleNamespace(search_analysis_with_coverage=checked_search,CoverageFilterQuery=CoveredQuery,coverage_view_sha256=d.view_digest),d.cb,d.cb,d.cb,d.cb)
        p=d.port(True,reader_factory=reader_factory)
        q=A.parse_query("field0=scope.condition&op0=coverage&value0=REVIEWED_NOT_FOUND",SPEC,coverage_enabled=True)
        self.assertEqual(p.search(q).matched_count,1);self.assertEqual(len(made),1)
        self.assertEqual(p.get(RID).coverage_revision,3);self.assertEqual(len(made),2);self.assertIsNot(made[0],made[1])
        with self.assertRaises(FormError):d.port(True,True,reader_factory)
        with self.assertRaises(FormError):d.port(False,reader_factory=reader_factory)
        with self.assertRaises(FormError):d.port(True,reader_factory=lambda *_:None).get(RID)
    def test_source_revoked_between_search_and_materialized_card(self):
        d=Domain();p=d.port(True,True);d.revoke=True
        q=A.parse_query("field0=scope.condition&op0=coverage&value0=REVIEWED_NOT_FOUND",SPEC,coverage_enabled=True)
        with self.assertRaises(RegistryConflict):p.search(q)
        self.assertEqual(d.rev,d.key_rev)
        self.assertEqual(p.get(RID).fields[0].coverage.state,"UNRECORDED")
    def test_unconfigured_strict_write_domain_still_fails_closed(self):
        d=Domain();p=d.port(True,True)
        cmd=A.AnalysisCommand(RID,"scope.condition",None,0,"fixture","SET_OVERRIDE","KNOWN","x","Fixture","b"*64,expected_registry_revision=1)
        with self.assertRaises(FormError):p.execute(cmd)
        self.assertFalse(d.calls)
if __name__=="__main__":main()
