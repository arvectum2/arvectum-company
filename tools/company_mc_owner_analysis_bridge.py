"""Typed injected analysis domain composition. No configured DB or credentials.
The TA domain owns catalog, reduction, filter semantics, revisions and mutations.
"""
from datetime import datetime,timezone
import json
from tools.company_mc_owner_registry import FormError,RegistryConflict
from tools.company_mc_owner_registry_bridge import OwnerBinding
from tools.company_mc_owner_analysis import (
    AnalysisCard,AnalysisPage,AnalysisCommand,AnalysisResult,FieldValue,Observation,Evidence,
    catalog_specs,validate_card,specs_map,editable,need,
)

OP={"state":"STATE","eq":"EQ","in":"IN","contains":"CONTAINS","gte":"GE","lte":"LE","between":"BETWEEN"}

def _evidence(rows):
    result=[]
    for e in rows:
        # Domain-validated bounded relative text, never a path to open.
        result.append(Evidence(str(e["kind"]),e.get("observed_at_utc")," · ".join(str(x) for x in (e.get("ref_id"),e.get("locator"),e.get("artifact_sha256")) if x)))
    return tuple(result)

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
        f.get("canonical_evidence_state"),f.get("canonical_evidence")) for f in v["fields"])
    card=AnalysisCard(v["deal_id"],row["title"],row.get("customer_name") or "",v["analysis_revision"],fields,archived=bool(row["archived"]),catalog_version=version,registry_revision=row["revision"])
    validate_card(card,specs_map(specs));return card

class LocalAnalysisPort:
    def __init__(self,*,binding,principal,session_factory,registry_service,analysis_service,analysis_schemas,catalog,catalog_raw,catalog_sha,clock=None,conflict_errors=(),catalog_version="1.1.0",owner_ui_policy=None,append_authority_factory=None,protected_mutations_required=False):
        need(type(binding) is OwnerBinding and principal.organization_id==binding.organization_id and principal.actor_id==binding.actor_id and principal.role=="owner")
        need(catalog.sha256==catalog_sha and catalog.version==catalog_version==json.loads(catalog_raw)["catalog_version"])
        self.binding=binding;self.principal=principal;self.sessions=session_factory;self.registry=registry_service;self.domain=analysis_service;self.schemas=analysis_schemas
        self.domain_catalog=catalog;self.specs=catalog_specs(catalog_raw,catalog_sha,catalog_version=catalog_version);self.pin=catalog_sha;self.clock=clock or (lambda:datetime.now(timezone.utc));self.conflict_errors=tuple(conflict_errors)+ (registry_service.RegisterConflict,)
        need(type(protected_mutations_required) is bool)
        self.owner_ui_policy=owner_ui_policy;self.append_authority_factory=append_authority_factory
        self.protected_mutations_required=protected_mutations_required or owner_ui_policy is not None
        need(append_authority_factory is None or callable(append_authority_factory))
        self.append_enabled=owner_ui_policy is not None and append_authority_factory is not None
        self.protected_enabled=owner_ui_policy is not None
    def catalog(self):return self.specs
    def _rows(self,session):
        rows=self.registry.list_owner_tenders(session,self.principal,include_archived=True)
        out={r["deal_id"]:r for r in rows};need(len(out)==len(rows));return out
    def get(self,deal_id):
        with self.sessions() as session:
            with session.begin():
                rows=self._rows(session);need(deal_id in rows,"Закупка не найдена в вашем реестре.")
                v=self.domain.get_analysis(session,self.principal,deal_id,catalog=self.domain_catalog)
                return _record(v,rows[deal_id],self.specs,self.domain_catalog.version,self.pin)
    def search(self,q):
        criteria=[{"field_id":p.field_id,"operator":OP[p.operator],"value":list(p.value) if isinstance(p.value,tuple) else p.value,
                   "include_inferred":p.include_inferred,"unit":p.unit} for p in q.predicates]
        try:query=self.schemas.FilterQuery.model_validate({"criteria":criteria,"include_archived":q.include_archived,"limit":40,"after_deal_id":q.after_deal_id,
                 "sort_field_id":q.sort_field_id,"sort_descending":q.sort_descending,"sort_unit":q.sort_unit,"sort_currency":q.sort_currency})
        except ValueError:raise FormError("Некорректное условие фильтра или сортировки.") from None
        with self.sessions() as session:
            with session.begin():
                try:r=self.domain.search_analysis(session,self.principal,query,catalog=self.domain_catalog)
                except self.conflict_errors:raise RegistryConflict("Выборка изменилась. Откройте первую страницу.") from None
                except ValueError:raise FormError("Некорректное условие фильтра или сортировки.") from None
                need(r["catalog_sha256"]==self.pin and r["catalog_version"]==self.domain_catalog.version)
                rows=self._rows(session);cards=[]
                for key in r["rows"]:
                    rid=key["deal_id"];need(rid in rows and rows[rid]["revision"]==key["registry_revision"])
                    v=self.domain.get_analysis(session,self.principal,rid,catalog=self.domain_catalog)
                    if v["analysis_revision"]!=key["analysis_revision"]:raise RegistryConflict("Сведения анализа изменились; обновите страницу.")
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
