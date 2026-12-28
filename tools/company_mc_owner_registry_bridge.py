"""AMC registry adapter over injected, owner-bound domain ports, no configured DB/API."""
from dataclasses import dataclass
from datetime import datetime,timezone
from typing import Protocol,Mapping
from uuid import UUID,uuid5
import hashlib,json,re
from tools.company_mc_owner_registry import (
    RegistrySnapshot,TenderCard,ContractCard,RegistryEvent,RegistryCommand,
    RegistryResult,RegistryConflict,FormError,RANKING_ACTIONS,
)

@dataclass(frozen=True)
class OwnerBinding:
    organization_id:str
    actor_id:str
    owner_identity_sha256:str
    label:str
    def __post_init__(self):
        if self.organization_id not in ("arvectum","sionika") or not self.actor_id or len(self.actor_id)>128 or not re.fullmatch("[0-9a-f]{64}",self.owner_identity_sha256):
            raise ValueError("owner scope")

class TenderPort(Protocol):
    binding:OwnerBinding
    def list(self)->list[dict]:...
    def command(self,payload:dict)->dict:...
    def history(self,deal_id:str)->list[dict]:...
class ContractPort(Protocol):
    binding:OwnerBinding
    def list(self)->list[dict]:...
    def command(self,cmd:RegistryCommand)->dict:...
    def history(self,contract_id:str)->list[dict]:...

def need(ok,message="Некорректные сведения реестра."):
    if not ok:raise FormError(message)
def nullable(x):return x or None
def money(v):
    need(v is None or type(v) is int and 1<=v<=10**15,"Укажите положительную сумму либо оставьте поле пустым.")
    return v

def tender_payload(cmd):
    """Stable exact request from form only, independent of mutable DB state."""
    need(cmd.entity=="tender")
    v=cmd.values
    out=dict(operation=cmd.action,deal_id=cmd.record_id,expected_revision=cmd.expected_revision,idempotency_key=cmd.idempotency_key)
    if v.get("reason"):out["correction_reason"]=v["reason"]
    if cmd.action=="CREATE":
        # Manual identity bound to the same request across retries; no invented source authority.
        out["create"]={"title":v["title"],"customer_name":nullable(v["buyer"]),"request_awm_prepare":False,
            "facts":{"identity":{"manual_id":"amc-"+cmd.idempotency_key},"law":v["law"],"source_url":v["source_url"],
                     "reported_procedure_id":nullable(v["reported_procedure_id"]),"reported_source":nullable(v["source"]),"reported_lot":nullable(v["lot_id"]), "reported_eis_url":v.get("reported_eis_url"),"reported_etp_url":v.get("reported_etp_url"),"service_kind":v["service_kind"],
                     "nmc_kopecks":money(v["nmc_kopecks"]),"complaint_status":nullable(v["complaint_status"]),"notes":nullable(v["notes"])}}
    elif cmd.action=="ADD_MISSING":
        fields={"buyer":"customer_name","source":"reported_source","source_url":"source_url","reported_eis_url":"reported_eis_url",
                "reported_etp_url":"reported_etp_url","nmc_kopecks":"nmc_kopecks","notes":"notes"}
        need(set(v)-{"reason"}<=set(fields) and bool(set(v)-{"reason"}))
        out["operation"]="EDIT";out["edit"]={fields[k]:money(value) if k=="nmc_kopecks" else value for k,value in v.items() if k!="reason"}
        need(all(x is not None and x!="" for x in out["edit"].values()))
    elif cmd.action=="EDIT":
        out["edit"]={"title":v["title"],"customer_name":nullable(v["buyer"]),"source_url":v["source_url"],
                     "reported_procedure_id":nullable(v["reported_procedure_id"]),"reported_source":nullable(v["source"]),"reported_lot":nullable(v["lot_id"]), "reported_eis_url":v.get("reported_eis_url"),"reported_etp_url":v.get("reported_etp_url"),"nmc_kopecks":money(v["nmc_kopecks"]),
                     "complaint_status":nullable(v["complaint_status"]),"notes":nullable(v["notes"])}
        if "service_kind" in v:out["edit"]["service_kind"]=v["service_kind"]
    elif cmd.action=="RECORD_SUBMITTED":
        need(v.get("attest") is True and v.get("submitted") is True)
        out["submit"]={"offer_kopecks":money(v["offer_kopecks"])}
        if v["submitted_date"] is not None:out["submit"]["submitted_date"]=v["submitted_date"]
    elif cmd.action=="RECORD_DECISION":
        need(v.get("attest") is True);out["decision"]={"owner_decision":v["decision"]}
    elif cmd.action=="RECORD_OUTCOME":
        need(v.get("attest") is True)
        out["outcome"]={"owner_outcome":v["outcome"],"award_kopecks":money(v["award_kopecks"])}
        if v["outcome_date"] is not None:out["outcome"]["outcome_date"]=v["outcome_date"]
    elif cmd.action in RANKING_ACTIONS:
        need(v.get("attest") is True and bool(v.get("reason")))
        out["operation"]="RECORD_RANKING";out["ranking"]=v["ranking"]
    elif cmd.action in ("ARCHIVE","RESTORE","RETRACT_SUBMISSION","REQUEST_AWM_PREPARE"):
        need(v.get("attest") is True)
    else:raise FormError("Неподдерживаемое действие.")
    return out

def _history(rows):
    return tuple(RegistryEvent(revision=x["revision"],action=x["operation"],recorded_at_utc=x.get("created_at"),reason=x.get("correction_reason") or x.get("reason") or "",provenance=x.get("source") or "OWNER_REPORTED") for x in rows[:100])

def _tender(v,binding,contracts,history=()):
    need(v["organization_id"]==binding.organization_id and v["source"]=="OWNER_REPORTED" and v["currency"]=="RUB")
    ident=v["identity"];handoffs=v["handoffs"]
    native=bool(ident.get("native_id"))
    if native:need(bool(ident.get("authority_id") and ident.get("namespace")) and ident.get("lot_confirmed") is True and not ident.get("manual_id"))
    h=handoffs[-1] if handoffs else None;state="NOT_REQUESTED";cid=None
    if h:
        hs=h["state"]
        state={"PENDING":"PENDING","REVOKED":"REVOKED","REVIEW_REQUIRED":"REVIEW_REQUIRED","ACKNOWLEDGED":"REVIEW_REQUIRED"}.get(hs,"REVIEW_REQUIRED")
        if hs=="ACKNOWLEDGED" and h["event_kind"]=="AWM_PREPARE":
            c=contracts.get(h["contract_id"])
            if c and c.get("deal_id")==v["deal_id"] and c.get("handoff_event_id")==h["handoff_event_id"] and c.get("owner_outcome_revision")==h["owner_outcome_revision"]:
                state="CREATED";cid=h["contract_id"]
    return TenderCard(deal_id=v["deal_id"],revision=v["revision"],title=v["title"],buyer=v["customer_name"] or "",
        source=v.get("reported_source") or "",law=v["law"],native_id=ident.get("native_id") or "",
        lot_id=v.get("reported_lot") or "",reported_procedure_id=v["reported_procedure_id"] or "",service_kind=v["service_kind"],
        source_url=v["source_url"],reported_eis_url=v.get("reported_eis_url"),reported_etp_url=v.get("reported_etp_url"),nmc_kopecks=v["nmc_kopecks"],offer_kopecks=v["offer_kopecks"],award_kopecks=v["award_kopecks"],
        submitted_date=v["submitted_date"],submitted=v["submitted"],submitted_instant=v["submitted_at_utc"],decision=v["owner_decision"],
        outcome=v["owner_outcome"],outcome_date=v["outcome_date"],outcome_instant=v["outcome_at_utc"],archived=v["archived"],
        awm_preparation_allowed=binding.organization_id=="arvectum" and v["service_kind"]=="WEB_MAINTENANCE" and v.get("reported_contract_state") is None,
        handoff_state=state,handoff_contract_id=cid,reported_contract_state=v.get("reported_contract_state"),reported_contract_kopecks=v.get("reported_contract_kopecks"),notes=v["notes"] or "",complaint_status=v["complaint_status"] or "",history=history,
        native_authority_id=ident.get("authority_id") or "",native_namespace=ident.get("namespace") or "",
        native_lot_id=ident.get("lot_id") if native else None,native_lot_confirmed=native,
        owner_place=v.get("owner_place"),owner_place_evidence=v.get("owner_place_evidence"),
        competitor_winner_kopecks=v.get("competitor_winner_kopecks"),competitor_winner_evidence=v.get("competitor_winner_evidence"))

def _contract(v,binding,history=()):
    need(v["organization_id"]==binding.organization_id and v["currency"]=="RUB" and v["company"]=="arvectum"
        and v["operational_admission"]=="NOT_INFERRED_FROM_CONTRACT_REGISTER")
    return ContractCard(contract_id=v["contract_id"],revision=v["revision"],title=v["title"] or "",
        customer=v["customer_name"] or "",linked_deal_id=v["deal_id"],number=v["contract_number"] or "",
        signed_date=v["contract_date"],amount_kopecks=v["amount_kopecks"],
        start_date=v["period_start"],end_date=v["period_end"],phase=v["business_phase"],signed_state=v["contract_state"],
        activation_state="UNKNOWN",archived=v["business_phase"]=="ARCHIVED",notes=v.get("owner_notes") or "",history=history)

class OwnerRegistryBridge:
    def __init__(self,binding,tenders,contracts=None,after_contract_commit=None,*,ranking_enabled=False):
        need(type(binding) is OwnerBinding and tenders.binding==binding)
        need(contracts is None or binding.organization_id=="arvectum" and contracts.binding==binding)
        need(type(ranking_enabled) is bool);self.ranking_enabled=ranking_enabled
        self.binding=binding;self.tenders=tenders;self.contracts=contracts
        self.protected_mutations_required=getattr(tenders,"protected_mutations_required",False) is True
        self.append_enabled=getattr(tenders,"append_enabled",False) is True
        self.protected_enabled=getattr(tenders,"protected_enabled",False) is True
        need(after_contract_commit is None or contracts is not None and callable(after_contract_commit))
        self.after_contract_commit=after_contract_commit;self.projection_notice=None
    def snapshot(self):
        cv=self.contracts.list() if self.contracts else []
        need(len(cv)==len({v["contract_id"] for v in cv}))
        by={v["contract_id"]:v for v in cv}
        contracts=tuple(_contract(v,self.binding,_history(self.contracts.history(v["contract_id"]))) for v in cv)
        tv=self.tenders.list();need(len(tv)==len({v["deal_id"] for v in tv}))
        tenders=tuple(_tender(v,self.binding,by,_history(self.tenders.history(v["deal_id"]))) for v in tv)
        return RegistrySnapshot(self.binding.label,tenders,contracts,False,contract_writable=self.contracts is not None,projection_notice=self.projection_notice,ranking_enabled=self.ranking_enabled)
    def _publish_after_commit(self):
        if self.after_contract_commit is None:return
        try:
            result=self.after_contract_commit(self.binding)
            state=result.state
            self.projection_notice=None if state in ("PUBLISHED","REFRESHED","UNCHANGED") else state if state in ("STALE_CANDIDATE","CONFLICT","BUSY","UNAVAILABLE","UNCONFIRMED_READBACK") else "UNAVAILABLE"
        except Exception:self.projection_notice="UNAVAILABLE"
    def execute(self,cmd):
        need(type(cmd) is RegistryCommand and cmd.owner_identity_sha256==self.binding.owner_identity_sha256,"Нет доступа к реестру.")
        if cmd.entity=="tender":
            need(cmd.action not in RANKING_ACTIONS or self.ranking_enabled,"Рейтинг не подключён.")
            if cmd.action=="ADD_MISSING":need(self.append_enabled,"Режим дополнения не подключён.")
            raw=self.tenders.command(tender_payload(cmd),append_missing=True) if cmd.action=="ADD_MISSING" else self.tenders.command(tender_payload(cmd))
            from tools.company_mc_owner_ui_mutation_bridge import VerifiedOwnerWrite
            v=raw.current if type(raw) is VerifiedOwnerWrite else raw
            need(v["organization_id"]==self.binding.organization_id)
            # UI does not ACK; exact internal domain consumer, if admitted, owns ACK.
            if cmd.action=="REQUEST_AWM_PREPARE":self._publish_after_commit()
            return RegistryResult(v["deal_id"],v["revision"],None,raw.readback if type(raw) is VerifiedOwnerWrite else None)
        if cmd.entity=="contract" and self.contracts:
            v=self.contracts.command(cmd);need(v["organization_id"]==self.binding.organization_id)
            self._publish_after_commit()
            return RegistryResult(v["contract_id"],v["revision"])
        raise FormError("Этот раздел недоступен для выбранной организации.")

class LocalTenderPort:
    """Explicit embedding boundary: caller supplies approved session factory,
    exact domain module/model, verified principal binding and clock. No default
    database configuration, and no SQL in AMC."""
    def __init__(self,binding,principal,session_factory,service,command_model,clock,conflict_errors=(),prepare_consumer=None,*,owner_ui_policy=None,owner_ui_catalog=None,append_authority_factory=None,protected_mutations_required=False):
        need(principal.organization_id==binding.organization_id and principal.actor_id==binding.actor_id and principal.role=="owner")
        self.binding=binding;self.principal=principal;self.sessions=session_factory;self.service=service;self.model=command_model;self.clock=clock;self.conflict_errors=conflict_errors;self.prepare_consumer=prepare_consumer
        need(prepare_consumer is None or binding.organization_id=="arvectum")
        need(type(protected_mutations_required) is bool)
        self.protected_mutations_required=protected_mutations_required or owner_ui_policy is not None
        self.owner_ui_policy=owner_ui_policy;self.owner_ui_catalog=owner_ui_catalog;self.append_authority_factory=append_authority_factory
        need(owner_ui_policy is None or owner_ui_catalog is not None)
        need(append_authority_factory is None or callable(append_authority_factory))
        self.append_enabled=owner_ui_policy is not None and append_authority_factory is not None
        self.protected_enabled=owner_ui_policy is not None
    def list(self):
        with self.sessions() as session:
            return self.service.list_owner_tenders(session,self.principal,include_archived=True)
    def history(self,deal_id):
        with self.sessions() as session:
            return self.service.list_owner_history(session,self.principal,deal_id)
    def command(self,payload,*,append_missing=False):
        from tools.company_mc_owner_ui_mutation_bridge import verified_owner_write,MutationReadbackUncertain
        need(type(append_missing) is bool)
        if append_missing:need(self.append_enabled,"Режим дополнения не подключён.")
        # Existing native legacy composition is preserved. In explicitly strict
        # mode an unavailable preimage writer must not permit existing edits.
        if self.protected_mutations_required and self.owner_ui_policy is None:
            raise FormError("Запись не выполнена: согласованный режим записи недоступен. Поиск доступен.")
        guarded=self.owner_ui_policy is not None
        commit_attempted=False
        try:
            c=self.model.model_validate_json(json.dumps(payload,ensure_ascii=False,allow_nan=False))
            with self.sessions() as session:
                with session.begin():
                    at=self.clock()
                    if guarded:
                        staged=self.owner_ui_policy.stage_owner_ui_registry(session,self.principal,c,catalog=self.owner_ui_catalog,
                            clock=at,append_missing=append_missing,append_authority=self.append_authority_factory() if (append_missing or c.operation=="CREATE") and self.append_authority_factory is not None else None)
                        result=staged["original_result"]
                    else:result=self.service.apply_owner_command(session,self.principal,c,clock=at)
                    # Only the explicit owner prepare, in this exact transaction.
                    if payload["operation"]=="REQUEST_AWM_PREPARE" and self.prepare_consumer is not None:
                        refs=[h for h in result["handoffs"] if h["event_kind"]=="AWM_PREPARE" and h["state"]=="PENDING" and h["owner_outcome_revision"]==result["revision"]]
                        need(len(refs)==1 and result["organization_id"]==self.binding.organization_id,"Запрос подготовки не подтверждён.")
                        h=refs[0];receipt=self.prepare_consumer(session,h["handoff_event_id"],at)
                        need((receipt.contract_id,receipt.organization_id,receipt.deal_id,receipt.handoff_event_id,receipt.owner_outcome_revision,receipt.contract_state,receipt.business_phase)==
                             (h["contract_id"],self.binding.organization_id,result["deal_id"],h["handoff_event_id"],h["owner_outcome_revision"],"DRAFT","PREPARATION"),"Подготовка договора не подтверждена.")
                    if not guarded:return result
                    commit_attempted=True
            # No verified copy claim until after successful outer commit and
            # fresh scoped readback of the retained bytes and matching event.
            with self.sessions() as read_session:
                with read_session.begin():
                    data=self.owner_ui_policy.verify_owner_ui_readback(read_session,self.principal,staged,self.owner_ui_catalog)
            return verified_owner_write(data,staged=staged,binding=self.binding,record_kind="tender",operation=c.operation,
                expected_revision=c.expected_revision,deal_id=c.deal_id,append_missing=append_missing)
        except Exception as exc:
            if commit_attempted:raise MutationReadbackUncertain("Сохранение могло завершиться. Проверьте карточку, не повторяйте вслепую.") from None
            if isinstance(exc,(self.service.RegisterConflict,*self.conflict_errors)):raise RegistryConflict() from None
            if isinstance(exc,(ValueError,LookupError,PermissionError)):raise FormError("Проверьте значения, историю и порядок действий карточки.") from None
            raise RuntimeError("registry unavailable") from None

_MANUAL_CONTRACT_NS=UUID("a686024e-6201-4cac-a902-05e01d60a3b7")
def _contract_money(v):
    need(v is None or type(v) is int and 0<=v<=10**15,"Проверьте сумму договора.")
    return v
def _contract_fields(v):
    return {"title":nullable(v["title"]),"customer_name":nullable(v["customer"]),
            "contract_number":nullable(v["number"]),"amount_kopecks":_contract_money(v["amount_kopecks"]),
            "period_start":v["start_date"],"period_end":v["end_date"],"contract_date":v["signed_date"],"owner_notes":nullable(v["notes"])}
def _owner_attestation(binding,cmd):
    # Server-bound owner assertion, NOT a signed-contract content hash or signature.
    need(type(cmd.form_issued_at_utc) is str and datetime.fromisoformat(cmd.form_issued_at_utc).utcoffset() is not None,"Подтверждение подписания требует актуальной формы.")
    raw={"organization_id":binding.organization_id,"actor_id":binding.actor_id,
         "owner_identity_sha256":binding.owner_identity_sha256,"idempotency_key":cmd.idempotency_key,
         "contract_id":cmd.record_id,"expected_revision":cmd.expected_revision,"action":cmd.action,
         "form_issued_at_utc":cmd.form_issued_at_utc,"values":dict(cmd.values)}
    return hashlib.sha256(json.dumps(raw,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()

class LocalContractPort:
    """Uses exact AWM domain functions with caller-owned repo context.
    No SQL or handoff consumer here; no real configuration supplied."""
    def __init__(self,binding,repo_context,domain,clock):
        need(binding.organization_id=="arvectum")
        self.binding=binding;self.repos=repo_context;self.domain=domain;self.clock=clock
    def list(self):
        with self.repos() as repo:
            return [r.owner_projection() for r in repo.list(self.binding.organization_id,include_archived=True)]
    def history(self,contract_id):
        with self.repos() as repo:
            return [{"revision":x.revision,"operation":x.action,"created_at":x.at,"reason":x.reason,"source":("LEGACY_OWNER_FACTS" if x.action=="LEGACY_IMPORT" else "OWNER_REPORTED_LINK" if x.action=="LINK_DEAL" else "OWNER_REPORTED")} for x in repo.audit(self.binding.organization_id,contract_id)]
    def command(self,cmd):
        need(cmd.owner_identity_sha256==self.binding.owner_identity_sha256 and cmd.entity=="contract")
        v=cmd.values;org=self.binding.organization_id
        args={"organization_id":org,"actor":self.binding.actor_id,"reason":v.get("reason") or "Ручное редактирование владельцем","key":cmd.idempotency_key,"at":self.clock()}
        rid=cmd.record_id;rev=cmd.expected_revision
        try:
            with self.repos() as repo:
                if cmd.action=="CREATE":
                    cid=str(uuid5(_MANUAL_CONTRACT_NS,json.dumps([org,cmd.idempotency_key],separators=(",",":"))))
                    r=self.domain.create(repo,contract_id=cid,fields=_contract_fields(v),**args)
                elif cmd.action=="EDIT":
                    r=self.domain.edit(repo,contract_id=rid,expected_revision=rev,changes=_contract_fields(v),**args)
                elif cmd.action in ("RECORD_PHASE","RECORD_SIGNATURE"):
                    need(v.get("attest") is True)
                    changes={"business_phase":v["phase"]} if cmd.action=="RECORD_PHASE" else {"contract_state":v["signed_state"],"contract_date":v["signed_date"]}
                    if cmd.action=="RECORD_SIGNATURE" and v["signed_state"]=="SIGNED":
                        changes.update(attestation="OWNER_RECORDED",attestation_sha256=_owner_attestation(self.binding,cmd))
                    r=self.domain.edit(repo,contract_id=rid,expected_revision=rev,changes=changes,**args)
                elif cmd.action=="ARCHIVE":
                    need(v.get("attest") is True);r=self.domain.archive(repo,contract_id=rid,expected_revision=rev,**args)
                elif cmd.action=="RESTORE":
                    need(v.get("attest") is True);r=self.domain.restore(repo,contract_id=rid,expected_revision=rev,**args)
                else:raise FormError("Неподдерживаемое действие договора.")
                return r.owner_projection()
        except self.domain.Conflict:raise RegistryConflict() from None
        except (ValueError,LookupError,PermissionError) as e:raise FormError("Проверьте значения и допустимость фазы договора.") from None
        except Exception:raise RuntimeError("registry unavailable") from None

def compose_postgres_owner_registry(*,binding,principal,session_factory,ta_service,command_model,
                                    clock,conflict_errors=(),awm_domain=None,awm_repository=None,
                                    handoff_module=None,writer_principal=None,after_contract_commit=None,ranking_enabled=False,owner_ui_policy=None,owner_ui_catalog=None,append_authority_factory=None,protected_mutations_required=False):
    """Production-shaped composition for an explicitly admitted server.
    The caller supplies an authenticated principal, scoped PG session factory
    and exact reviewed domain modules. No connection string/credential lookup,
    import-path guessing, network, migration or route mounting here. No DB
    connection occurs while constructing this object.
    """
    from contextlib import contextmanager
    if binding.organization_id=="arvectum":
        need(all(x is not None for x in (awm_domain,awm_repository,handoff_module,writer_principal)))
        need(writer_principal.organization_id==binding.organization_id and writer_principal.role=="awm_contract_writer" and bool(writer_principal.actor_id))
        create=handoff_module.psycopg_domain_adapter(awm_domain,awm_repository)
        def prepare(session,handoff_event_id,at):
            return handoff_module.consume_prepare(session,writer_principal,handoff_event_id,create,clock=at)
        @contextmanager
        def repo_context():
            with session_factory() as session:
                with session.begin():
                    connection=session.connection()
                    need(connection.dialect.name=="postgresql" and connection.dialect.driver=="psycopg","Требуется согласованное подключение PostgreSQL.")
                    driver=connection.connection.driver_connection
                    from psycopg.pq import TransactionStatus
                    # SQLAlchemy's logical begin may leave a fresh psycopg
                    # connection IDLE until its first statement. Start the
                    # existing caller transaction with a constant, no domain
                    # data SQL; the AWM repository owns all business SQL.
                    if driver.info.transaction_status==TransactionStatus.IDLE:
                        connection.exec_driver_sql("SELECT 1")
                    need(driver.info.transaction_status==TransactionStatus.INTRANS)
                    yield awm_repository(driver)
        cp=LocalContractPort(binding,repo_context,awm_domain,clock)
    else:
        need(all(x is None for x in (awm_domain,awm_repository,handoff_module,writer_principal,after_contract_commit)))
        prepare=None;cp=None
    tp=LocalTenderPort(binding,principal,session_factory,ta_service,command_model,clock,conflict_errors,prepare,owner_ui_policy=owner_ui_policy,owner_ui_catalog=owner_ui_catalog,append_authority_factory=append_authority_factory,protected_mutations_required=protected_mutations_required)
    return OwnerRegistryBridge(binding,tp,cp,after_contract_commit,ranking_enabled=ranking_enabled)
