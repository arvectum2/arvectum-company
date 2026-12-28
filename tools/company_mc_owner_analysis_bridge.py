"""Typed injected analysis domain composition. No configured DB or credentials.
The TA domain owns catalog, reduction, filter semantics, revisions and mutations.
"""
from datetime import datetime,timezone
from dataclasses import dataclass
import json,re
from tools.company_mc_owner_registry import FormError,RegistryConflict
from tools.company_mc_owner_registry_bridge import OwnerBinding
from tools.company_mc_owner_analysis import (
    AnalysisCard,AnalysisPage,AnalysisCommand,AnalysisResult,FieldValue,Observation,Evidence,Coverage,Provenance,validate_coverage,
    catalog_specs,validate_card,specs_map,editable,need,
)

OP={"state":"STATE","coverage":"COVERAGE","eq":"EQ","in":"IN","contains":"CONTAINS","gte":"GE","lte":"LE","between":"BETWEEN"}

def _evidence(rows):
    result=[]
    for e in rows:
        # Domain-validated bounded relative text, never a path to open.
        result.append(Evidence(str(e["kind"]),e.get("observed_at_utc")," · ".join(str(x) for x in (e.get("ref_id"),e.get("locator"),e.get("artifact_sha256")) if x),e["kind"],e.get("artifact_sha256"),e.get("ref_id"),e.get("source_revision"),e.get("locator")))
    return tuple(result)

def _coverage(v):
    if v is None:return None
    legacy={"state","source_revision","reviewed_at_utc","evidence_refs","scope"}
    need(type(v) is dict and set(v) in (legacy,legacy|{"condition_summary"}) and type(v["evidence_refs"]) is list)
    if "condition_summary" in v:
        need((v["state"]=="QUALIFIED_CONDITION_FOUND")==(v["condition_summary"] is not None))
    result=Coverage(v["state"],v["source_revision"],v["reviewed_at_utc"],v["scope"],_evidence(v["evidence_refs"]),v.get("condition_summary"))
    return validate_coverage(result)

def _provenance(v):
    if v is None:return None
    need(type(v) is dict and set(v)=={"state","source_traceability","legal_current_status","owner_review"})
    return Provenance(v["state"],v["source_traceability"],v["legal_current_status"],v["owner_review"])

def _observation(v,*,owner=False,assertion=False):
    if v is None:return None
    fact=v["fact"] if owner else v
    return Observation(fact["state"],fact.get("value"),"OWNER" if owner else v.get("origin"),
        v.get("observed_at_utc") if assertion else v.get("as_of_utc"),v.get("source_revision"),
        _evidence(v.get("evidence_refs",[])),v.get("reason") if owner else v.get("override_reason") or v.get("note"),
        v.get("verification","UNVERIFIED"),v.get("review_required",fact["state"]!="KNOWN" or not owner))

def _record(v,row,specs,version,pin):
    need(v["deal_id"]==row["deal_id"] and v["registry_revision"]==row["revision"] and v["catalog_version"]==version and v["catalog_sha256"]==pin)
    fields=tuple(FieldValue(f["field_id"],f["item_id"],tuple(_observation(a,assertion=True) for a in f["extracted"]),
        _observation(f["owner_override"],owner=True),_observation(f["effective"]),
        f.get("canonical_evidence_state"),f.get("canonical_evidence"),_coverage(f.get("coverage")),_provenance(f.get("provenance"))) for f in v["fields"])
    card=AnalysisCard(v["deal_id"],row["title"],row.get("customer_name") or "",v["analysis_revision"],fields,archived=bool(row["archived"]),catalog_version=version,registry_revision=row["revision"],coverage_revision=v.get("coverage_revision"),coverage_receipts=v.get("coverage_receipts"))
    validate_card(card,specs_map(specs));return card

@dataclass(frozen=True)
class CoverageReadDomain:
    """Server-injected trusted read-only coverage capabilities, never browser-selected.

    The domain modules own the persisted stream, qualified source custody and
    complete-cohort query. These four callables must come from the admitted
    server composition; no filesystem paths or proof resolver originate in UI.
    """
    coverage_service:object
    coverage_query:object
    resolve_review:object
    verify_receipt:object
    qualify_refs:object
    source_current:object
    def __post_init__(self):
        need(callable(getattr(self.coverage_service,"get_analysis_with_coverage",None))
             and callable(getattr(self.coverage_query,"search_analysis_with_coverage",None))
             and callable(getattr(self.coverage_query,"coverage_view_sha256",None))
             and callable(getattr(getattr(self.coverage_query,"CoverageFilterQuery",None),"model_validate",None))
             and all(callable(f) for f in (self.resolve_review,self.verify_receipt,self.qualify_refs,self.source_current)))
    def _callbacks(self):
        return {"resolve_review":self.resolve_review,"verify_receipt":self.verify_receipt,
                "qualify_refs":self.qualify_refs,"source_current":self.source_current}
    def get(self,session,principal,deal_id,*,catalog,now):
        v=self.coverage_service.get_analysis_with_coverage(session,principal,deal_id,catalog=catalog,now=now,**self._callbacks())
        need(type(v) is dict and type(v.get("coverage_revision")) is int and type(v.get("coverage_receipts")) is int
             and 0<=v["coverage_revision"]<=v["coverage_receipts"] and type(v.get("fields")) is list
             and all(type(f) is dict and type(f.get("coverage")) is dict and "condition_summary" in f["coverage"]
                     and type(f.get("provenance")) is dict for f in v["fields"]))
        return v
    def view_digest(self,snapshot):
        digest=self.coverage_query.coverage_view_sha256(snapshot)
        need(type(digest) is str and re.fullmatch(r"[a-f0-9]{64}",digest) is not None)
        return digest
    def query(self,payload):return self.coverage_query.CoverageFilterQuery.model_validate(payload)
    def search(self,session,principal,query,*,catalog,now):
        return self.coverage_query.search_analysis_with_coverage(session,principal,query,catalog=catalog,now=now,**self._callbacks())

class LocalAnalysisPort:
    def __init__(self,*,binding,principal,session_factory,registry_service,analysis_service,analysis_schemas,catalog,catalog_raw,catalog_sha,clock=None,conflict_errors=(),catalog_version="1.1.0",owner_ui_policy=None,append_authority_factory=None,protected_mutations_required=False,coverage_enabled=False,coverage_read_domain=None,coverage_read_factory=None):
        need(type(binding) is OwnerBinding and principal.organization_id==binding.organization_id and principal.actor_id==binding.actor_id and principal.role=="owner")
        need(catalog.sha256==catalog_sha and catalog.version==catalog_version==json.loads(catalog_raw)["catalog_version"])
        self.binding=binding;self.principal=principal;self.sessions=session_factory;self.registry=registry_service;self.domain=analysis_service;self.schemas=analysis_schemas
        self.domain_catalog=catalog;self.specs=catalog_specs(catalog_raw,catalog_sha,catalog_version=catalog_version);self.pin=catalog_sha;self.clock=clock or (lambda:datetime.now(timezone.utc));self.conflict_errors=tuple(conflict_errors)+ (registry_service.RegisterConflict,)
        need(type(protected_mutations_required) is bool and type(coverage_enabled) is bool)
        static=type(coverage_read_domain) is CoverageReadDomain and coverage_read_factory is None
        scoped=coverage_read_domain is None and callable(coverage_read_factory)
        need((coverage_enabled and (static or scoped)) or (not coverage_enabled and coverage_read_domain is None and coverage_read_factory is None))
        self.coverage_enabled=coverage_enabled;self.coverage_reader=coverage_read_domain;self.coverage_reader_factory=coverage_read_factory
        self.owner_ui_policy=owner_ui_policy;self.append_authority_factory=append_authority_factory
        self.protected_mutations_required=protected_mutations_required or owner_ui_policy is not None
        need(append_authority_factory is None or callable(append_authority_factory))
        self.append_enabled=owner_ui_policy is not None and append_authority_factory is not None
        self.protected_enabled=owner_ui_policy is not None
    def catalog(self):return self.specs
    def _rows(self,session):
        rows=self.registry.list_owner_tenders(session,self.principal,include_archived=True)
        out={r["deal_id"]:r for r in rows};need(len(out)==len(rows));return out
    def _read_domain(self,session,now):
        # Construct request-scoped evidence custody only inside this transaction.
        # The trusted factory receives the authenticated principal and fixed clock;
        # never a browser-supplied source, actor, path, or receipt.
        reader=self.coverage_reader
        if self.coverage_reader_factory is not None:
            reader=self.coverage_reader_factory(session,self.principal,now)
        if self.coverage_enabled:need(type(reader) is CoverageReadDomain)
        else:need(reader is None)
        return reader
    def _get_snapshot(self,session,deal_id,reader,now=None):
        if reader is not None:
            return reader.get(session,self.principal,deal_id,catalog=self.domain_catalog,now=now)
        return self.domain.get_analysis(session,self.principal,deal_id,catalog=self.domain_catalog)
    def get(self,deal_id):
        now=self.clock() if self.coverage_enabled else None
        with self.sessions() as session:
            with session.begin():
                rows=self._rows(session);need(deal_id in rows,"Закупка не найдена в вашем реестре.")
                reader=self._read_domain(session,now)
                v=self._get_snapshot(session,deal_id,reader,now)
                return _record(v,rows[deal_id],self.specs,self.domain_catalog.version,self.pin)
    def search(self,q):
        need(self.coverage_enabled or all(p.operator!="coverage" for p in q.predicates),"Фильтр проверки документации пока недоступен.")
        criteria=[{"field_id":p.field_id,"operator":OP[p.operator],"value":list(p.value) if isinstance(p.value,tuple) else p.value,
                   "include_inferred":p.include_inferred,"unit":p.unit} for p in q.predicates]
        payload={"criteria":criteria,"include_archived":q.include_archived,"limit":40,"after_deal_id":q.after_deal_id,
                 "sort_field_id":q.sort_field_id,"sort_descending":q.sort_descending,"sort_unit":q.sort_unit,"sort_currency":q.sort_currency}
        now=self.clock() if self.coverage_enabled else None
        with self.sessions() as session:
            with session.begin():
                reader=self._read_domain(session,now)
                try:query=(reader.query if reader is not None else self.schemas.FilterQuery.model_validate)(payload)
                except ValueError:raise FormError("Некорректное условие фильтра или сортировки.") from None
                try:
                    r=(reader.search(session,self.principal,query,catalog=self.domain_catalog,now=now)
                       if reader is not None else self.domain.search_analysis(session,self.principal,query,catalog=self.domain_catalog))
                except self.conflict_errors:raise RegistryConflict("Выборка изменилась. Откройте первую страницу.") from None
                except ValueError:raise FormError("Некорректное условие фильтра или сортировки.") from None
                need(r["catalog_sha256"]==self.pin and r["catalog_version"]==self.domain_catalog.version)
                rows=self._rows(session);cards=[]
                for key in r["rows"]:
                    rid=key["deal_id"];need(rid in rows and rows[rid]["revision"]==key["registry_revision"])
                    v=self._get_snapshot(session,rid,reader,now)
                    if v["analysis_revision"]!=key["analysis_revision"]:raise RegistryConflict("Сведения анализа изменились; обновите страницу.")
                    if reader is not None:
                        if (type(key.get("coverage_revision")) is not int or v["coverage_revision"]!=key["coverage_revision"]
                            or type(key.get("coverage_view_sha256")) is not str
                            or reader.view_digest(v)!=key["coverage_view_sha256"]):
                            raise RegistryConflict("Сведения проверки документации изменились; обновите страницу.")
                    cards.append(_record(v,rows[rid],self.specs,self.domain_catalog.version,self.pin))
                return AnalysisPage(self.binding.label,tuple(cards),r["matched_count"],q.after_deal_id,r["next_after_deal_id"],catalog_version=self.domain_catalog.version)
    def execute(self,cmd):
        from tools.company_mc_owner_ui_mutation_bridge import verified_owner_write,MutationReadbackUncertain
        need(type(cmd) is AnalysisCommand and cmd.owner_identity_sha256==self.binding.owner_identity_sha256)
        need(cmd.field_id in specs_map(self.specs) and editable(specs_map(self.specs)[cmd.field_id]))
        append_missing=cmd.operation=="ADD_MISSING_OVERRIDE"
        if append_missing:need(self.append_enabled,"Режим дополнения не подключён.")
        if self.protected_mutations_required and self.owner_ui_policy is None:
            raise FormError("Изменение не выполнено: защищённая копия предыдущей версии недоступна.")
        if self.protected_mutations_required:
            need(type(cmd.expected_registry_revision) is int and cmd.expected_registry_revision>0,"Откройте актуальную карточку закупки.")
        payload={"deal_id":cmd.deal_id,"expected_revision":cmd.expected_revision,"idempotency_key":cmd.idempotency_key,
                 "operation":"SET_OVERRIDE" if append_missing else cmd.operation,"field_id":cmd.field_id,"item_id":cmd.item_id,"reason":cmd.reason,"evidence_refs":[]}
        if self.protected_mutations_required:payload["expected_registry_revision"]=cmd.expected_registry_revision
        if payload["operation"]=="SET_OVERRIDE":payload["fact"]={"state":cmd.state,"value":cmd.value}
        guarded=self.owner_ui_policy is not None;commit_attempted=False
        try:
            typed=self.schemas.AnalysisCommand.model_validate(payload)
            with self.sessions() as session:
                with session.begin():
                    if guarded:
                        staged=self.owner_ui_policy.stage_owner_ui_analysis(session,self.principal,typed,catalog=self.domain_catalog,
                            clock=self.clock(),append_missing=append_missing,append_authority=self.append_authority_factory() if (append_missing) and self.append_authority_factory is not None else None)
                        commit_attempted=True
                    else:
                        r=self.domain.apply_analysis_command(session,self.principal,typed,catalog=self.domain_catalog,clock=self.clock())
                        need(r["deal_id"]==cmd.deal_id and r["catalog_sha256"]==self.pin)
            if not guarded:return AnalysisResult(r["deal_id"],r["analysis_revision"])
            with self.sessions() as read_session:
                with read_session.begin():
                    data=self.owner_ui_policy.verify_owner_ui_readback(read_session,self.principal,staged,self.domain_catalog)
            write=verified_owner_write(data,staged=staged,binding=self.binding,record_kind="analysis",operation=typed.operation,
                expected_revision=typed.expected_revision,expected_registry_revision=typed.expected_registry_revision,
                deal_id=typed.deal_id,append_missing=append_missing)
            need(write.current["catalog_sha256"]==self.pin)
            return AnalysisResult(write.current["deal_id"],write.current["analysis_revision"],write.readback)
        except Exception as exc:
            if commit_attempted:raise MutationReadbackUncertain("Сохранение могло завершиться. Проверьте карточку, не повторяйте вслепую.") from None
            if isinstance(exc,self.conflict_errors):raise RegistryConflict("Анализ уже изменился. Откройте свежую форму.") from None
            if isinstance(exc,(ValueError,LookupError,PermissionError)):raise FormError("Значение не соответствует справочнику или защищённому порядку изменения.") from None
            raise RuntimeError("analysis unavailable") from None
