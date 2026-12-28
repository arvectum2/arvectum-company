"""Optional owner-facing append/protected-replacement presentation.

No admission, backup, confirmation, mutation or transport is performed here.
A future trusted domain port must supply the exact history and retained
preimage receipt. A current null value alone is never an append admission.
This module is not mounted by the existing owner server.
"""
from dataclasses import dataclass
from html import escape
import re,json,hashlib
from uuid import UUID

SAFE_ID=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}")
SHA=re.compile(r"[0-9a-f]{64}")
CORRELATION=re.compile(r"[A-Za-z0-9:_-]{1,128}")
FIELD=re.compile(r"[a-z][a-z0-9_.]{0,127}")
APPEND_SCOPES={
    "tender_create_append_only":("tender","registry",("CREATE",)),
    "tender_add_missing":("tender","registry",("FILL_MISSING","NO_CHANGE")),
    "tender_analysis_add_unknown":("analysis","analysis",("FILL_MISSING","NO_CHANGE")),
}
MISSING_FIELDS=frozenset(("customer_name","source_url","reported_etp_url","reported_eis_url","reported_source","nmc_kopecks","notes"))
CREATE_FIELDS=frozenset(("title","customer_name","law","reported_procedure_id","source_url","reported_source","reported_etp_url","reported_eis_url","service_kind","nmc_kopecks","notes"))
APPEND_KEYS=frozenset(("stream","deal_id","committed_revision","event_ids","event_pins","changed_fields","replayed","tender",
    "current_revision","committed_revision_is_current","no_change","change_kind","before_revision","after_revision","preimage_backup"))

@dataclass(frozen=True)
class PreimageReceipt:
    """Presentation DTO from a trusted backend, not parsed from a browser."""
    record_kind:str
    record_id:str
    previous_revision:int
    receipt_id:str
    preimage_sha256:str
    state:str
    retained_payload_verified:bool=False # only from verified retained copy, never a hash alone

@dataclass(frozen=True)
class MutationReadback:
    record_kind:str
    record_id:str
    change_kind:str
    state:str
    before_revision:int
    after_revision:int
    current_revision:int
    event_ids:tuple[str,...]=()
    event_pins:tuple[str,...]=()
    preimage:PreimageReceipt|None=None
    preimage_backup_state:str|None=None
    replayed:bool=False
    domain_no_change:bool=False

@dataclass(frozen=True)
class AppendExpectation:
    """Exact immutable context of the already admitted request; not browser input."""
    operation:str
    correlation_id:str
    organization_id:str
    before_revision:int
    deal_id:str|None=None
    requested_fields:tuple[object,...]=()
    create_values:tuple[tuple[str,object],...]=()

@dataclass(frozen=True)
class MutationPolicyView:
    """Explicit optional feature. UI wiring must inject a verified domain result."""
    backend_policy_admitted:bool=False # append-only policy
    protected_policy_admitted:bool=False # separate verified retained-preimage contract
    readback:MutationReadback|None=None

def safe_id(x):
    return type(x) is str and bool(SAFE_ID.fullmatch(x))

def valid_preimage(receipt,result):
    return (type(receipt) is PreimageReceipt and receipt.state=="VERIFIED" and receipt.retained_payload_verified is True
        and receipt.record_kind==result.record_kind and receipt.record_id==result.record_id
        and type(receipt.previous_revision) is int and receipt.previous_revision==result.before_revision
        and receipt.previous_revision>=(0 if result.record_kind=="analysis" else 1) and safe_id(receipt.receipt_id)
        and type(receipt.preimage_sha256) is str and bool(SHA.fullmatch(receipt.preimage_sha256)))

def _revisions(result):
    return (all(type(v) is int and v>=0 for v in (result.before_revision,result.after_revision,result.current_revision))
        and result.before_revision<=result.after_revision<=result.current_revision)

def _uuid_id(x):
    if not safe_id(x):return False
    try:return str(UUID(x))==x
    except (TypeError,ValueError):return False

def _events(result):
    ids,pins=result.event_ids,result.event_pins
    return (type(ids) is tuple and type(pins) is tuple and len(ids)==len(pins)==result.after_revision-result.before_revision
        and len(ids)<=5000 and all(_uuid_id(x) for x in ids) and len(set(ids))==len(ids)
        and all(type(x) is str and bool(SHA.fullmatch(x)) for x in pins))

def _analysis_key(raw):
    if type(raw) is not dict or set(raw)!={"field_id","item_id"} or type(raw["field_id"]) is not str or not FIELD.fullmatch(raw["field_id"]):return None
    item=raw["item_id"]
    if item is not None and not safe_id(item):return None
    return raw["field_id"],item

def _create_projection(expected):
    if type(expected.create_values) is not tuple or len(expected.create_values)!=len(CREATE_FIELDS):return None
    if not all(type(x) is tuple and len(x)==2 and type(x[0]) is str for x in expected.create_values):return None
    values=dict(expected.create_values)
    if set(values)!=CREATE_FIELDS:return None
    required=("title","law","reported_procedure_id","source_url","service_kind")
    if not all(type(values[k]) is str and bool(values[k]) for k in required):return None
    if values["law"] not in ("44","223","OTHER","UNKNOWN") or values["service_kind"] not in ("WEB_MAINTENANCE","OTHER","UNKNOWN"):return None
    if any(v is not None and type(v) is not str for k,v in values.items() if k!="nmc_kopecks"):return None
    price=values["nmc_kopecks"]
    if price is not None and (type(price) is not int or not 1<=price<=10**15):return None
    number=values["reported_procedure_id"]
    manual="chat:"+hashlib.sha256(json.dumps(["number",number],ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    identity={"manual_id":manual,"authority_id":None,"namespace":None,"native_id":None,"lot_id":None,"lot_confirmed":False}
    fixed={"archived":False,"currency":"RUB","handoffs":[],"identity":identity,"native_workflow_status":"NEW",
          "owner_decision":"UNDECIDED","owner_outcome":"PENDING","source":"OWNER_REPORTED","submitted":False}
    nulls=("award_kopecks","competitor_winner_evidence","competitor_winner_kopecks","complaint_status","legacy_origin",
           "offer_kopecks","outcome_at_utc","outcome_date","owner_place","owner_place_evidence","reported_contract_kopecks",
           "reported_contract_state","reported_lot","submitted_at_utc","submitted_date")
    initial={**fixed,**values,**{k:None for k in nulls}}
    return initial,{k for k,v in initial.items() if v is not None}

def from_domain_append_readback(payload,*,expected):
    """Adapt only the trusted exact append invocation's current readback.

    Scope, operation, correlation, expected revision and requested fields come
    from the admitted caller, not the response or a browser. The backend owns
    authorization, retained audit events and complete historical eligibility.
    """
    if type(expected) is not AppendExpectation or type(expected.operation) is not str or expected.operation not in APPEND_SCOPES:return None
    if (type(expected.correlation_id) is not str or not CORRELATION.fullmatch(expected.correlation_id)
        or expected.organization_id!="arvectum"
        or type(expected.before_revision) is not int or expected.before_revision<0
        or type(expected.requested_fields) is not tuple):return None
    record_kind,stream,kinds=APPEND_SCOPES[expected.operation]
    create=expected.operation=="tender_create_append_only"
    if create:
        if expected.deal_id is not None or expected.before_revision!=0 or expected.requested_fields:return None
        created=_create_projection(expected)
        if created is None:return None
    elif not safe_id(expected.deal_id) or expected.create_values:return None
    if type(payload) is not dict or set(payload)!={"schema","operation","correlation_id","state","data"}:return None
    if (payload["schema"]!="tender.owner-chat-service/1" or payload["operation"]!=expected.operation
        or payload["correlation_id"]!=expected.correlation_id or type(payload["data"]) is not dict):return None
    d=payload["data"]
    if set(d)!=APPEND_KEYS|({"analysis"} if stream=="analysis" else set()) or d["stream"]!=stream:return None
    kind=d["change_kind"]
    if kind not in kinds or d["before_revision"]!=expected.before_revision:return None
    if type(d["no_change"]) is not bool or d["no_change"]!=(kind=="NO_CHANGE") or type(d["replayed"]) is not bool:return None
    if payload["state"]!=("READBACK_PASS" if kind=="NO_CHANGE" else "COMMITTED_READBACK_PASS"):return None
    ids,pins,changed=d["event_ids"],d["event_pins"],d["changed_fields"]
    if type(ids) is not list or type(pins) is not list or type(changed) is not list:return None
    if (not changed)!=(kind=="NO_CHANGE"):return None
    if type(d["preimage_backup"]) is not dict or d["preimage_backup"]!={"state":"NOT_REQUIRED"}:return None
    if not safe_id(d["deal_id"]) or not create and d["deal_id"]!=expected.deal_id:return None
    if type(d["committed_revision"]) is not int or d["committed_revision"]!=d["after_revision"]:return None
    if type(d["committed_revision_is_current"]) is not bool or d["committed_revision_is_current"]!=(d["current_revision"]==d["committed_revision"]):return None
    tender=d["tender"]
    if type(tender) is not dict or tender.get("deal_id")!=d["deal_id"] or tender.get("organization_id")!=expected.organization_id:return None
    if type(tender.get("revision")) is not int or tender["revision"]<1:return None
    if stream=="registry":
        if tender["revision"]!=d["current_revision"] or not all(type(k) is str and FIELD.fullmatch(k) and k in tender for k in changed):return None
        if len(set(changed))!=len(changed):return None
        if not create:
            if not expected.requested_fields or not all(type(k) is str and k in MISSING_FIELDS for k in expected.requested_fields):return None
            if len(set(expected.requested_fields))!=len(expected.requested_fields):return None
            if kind!="NO_CHANGE" and set(changed)!=set(expected.requested_fields):return None
        else:
            initial,change_set=created
            if (set(changed)!=change_set or type(tender.get("identity")) is not dict or tender["identity"]!=initial["identity"]
                or tender["identity"].get("lot_confirmed") is not False):return None
            if tender["revision"]==1:
                if not all(k in tender and type(tender[k]) is type(v) and tender[k]==v for k,v in initial.items()):return None
    else:
        card=d["analysis"]
        if type(card) is not dict or card.get("deal_id")!=d["deal_id"]:return None
        if type(card.get("analysis_revision")) is not int or card["analysis_revision"]!=d["current_revision"]:return None
        if not expected.requested_fields:return None
        keys=tuple(_analysis_key(x) for x in changed)
        requested=tuple(_analysis_key(x) for x in expected.requested_fields)
        if any(k is None for k in keys+requested) or len(set(keys))!=len(keys) or len(set(requested))!=len(requested):return None
        if not set(keys)<=set(requested) or kind!="NO_CHANGE" and len(keys)!=len(ids):return None
        if d["committed_revision_is_current"]:
            rows=card.get("fields")
            if type(rows) is not list or len(rows)>5000:return None
            addresses=tuple(_analysis_key({k:f.get(k) for k in ("field_id","item_id")}) if type(f) is dict and {"field_id","item_id"}<=set(f) else None for f in rows)
            if any(x is None for x in addresses) or len(set(addresses))!=len(addresses) or not set(requested)<=set(addresses):return None
    r=MutationReadback(record_kind,d["deal_id"],kind,payload["state"],d["before_revision"],d["after_revision"],
        d["current_revision"],tuple(ids),tuple(pins),preimage_backup_state="NOT_REQUIRED",replayed=d["replayed"],domain_no_change=d["no_change"])
    if not _revisions(r) or not _events(r):return None
    if kind=="NO_CHANGE":
        if r.after_revision!=r.before_revision:return None
    elif stream=="registry" and r.after_revision!=r.before_revision+1:return None
    elif r.after_revision<=r.before_revision:return None
    return r

def render_mutation_readback(result):
    """Only render a success/backup claim from a complete scoped backend witness."""
    if type(result) is not MutationReadback:
        return '<p class="muted">Результат операции не подтверждён.</p>'
    if not (result.record_kind in ("tender","contract","analysis") and safe_id(result.record_id)
        and type(result.replayed) is bool and type(result.domain_no_change) is bool and _revisions(result) and _events(result)):
        return '<p class="muted">Результат операции не подтверждён.</p>'
    kind=result.change_kind
    if kind=="NO_CHANGE" and result.state=="READBACK_PASS" and result.after_revision==result.before_revision and result.preimage is None and result.preimage_backup_state=="NOT_REQUIRED":
        suffix=(" Повтор того же запроса; новой записи не создано." if result.replayed else "")
        if result.current_revision>result.after_revision:suffix+=" Сейчас карточка имеет более новую версию "+str(result.current_revision)+"."
        return '<p class="mutation-result">Изменений нет. Новая версия и событие не создавались.'+suffix+'</p>'
    if result.state!="COMMITTED_READBACK_PASS" or result.after_revision<=result.before_revision:
        return '<p class="muted">Сохранение не подтверждено. Не повторяйте операцию вслепую: проверьте карточку.</p>'
    suffix=' Версия '+str(result.after_revision)+'.'
    if result.replayed:suffix+=' Повтор того же запроса; новой записи не создано.'
    if result.current_revision>result.after_revision:
        suffix+=' Сейчас карточка имеет более новую версию '+str(result.current_revision)+'.'
    if kind in ("CREATE","FILL_MISSING") and result.preimage is None and result.preimage_backup_state=="NOT_REQUIRED":
        if (kind=="CREATE" and (result.record_kind=="analysis" or result.before_revision!=0 or result.after_revision!=1)) or (kind=="FILL_MISSING" and result.record_kind!="analysis" and result.before_revision==0):
            return '<p class="muted">Тип сохранения не подтверждён.</p>'
        label="Новая карточка создана." if kind=="CREATE" else "Добавлены ранее отсутствовавшие сведения."
        return '<p class="mutation-result">'+label+suffix+'</p>'
    if kind in ("REPLACE_EXISTING","CLEAR_EXISTING","ARCHIVE","RESTORE"):
        if result.replayed and result.preimage is None and result.preimage_backup_state=="HISTORICAL_UNAVAILABLE":
            return ('<p class="muted">Повтор ранее выполненной операции; новых изменений нет. Историческая защищённая копия не подтверждена.'
                +suffix+'</p>')
        if result.preimage_backup_state!="VERIFIED" or not valid_preimage(result.preimage,result):
            return '<p class="muted">Сохранение с защищённой копией предыдущей версии не подтверждено. Проверьте историю и результат.</p>'
        p=result.preimage
        title={"REPLACE_EXISTING":"Существующие сведения изменены.","CLEAR_EXISTING":"Ручное значение снято; история сохранена.",
               "ARCHIVE":"Карточка архивирована; удаление не выполнялось.","RESTORE":"Карточка восстановлена из архива."}[kind]
        if result.domain_no_change:title="Сведения не изменились; версия и история записаны."
        return ('<p class="mutation-result">'+title+suffix+
            ' Защищённая копия версии '+str(p.previous_revision)+' подтверждена; квитанция '+escape(p.receipt_id)+
            '.</p>')
    return '<p class="muted">Тип сохранения не подтверждён.</p>'

def render_policy(view,*,scope=()):
    if type(view) is not MutationPolicyView or type(view.backend_policy_admitted) is not bool or type(view.protected_policy_admitted) is not bool:
        raise ValueError("mutation policy view")
    if not view.backend_policy_admitted and not view.protected_policy_admitted:
        return ('<p class="muted">Дополнение и замена разделены в проекте интерфейса. Проверка истории и отдельной '
                'защищённой копии перед заменой ещё не подключена; не считайте историю резервной копией.</p>')
    out=('<p class="muted">Архивирование закупки — отдельное действие владельца, без удаления. Договоры AWM остаются отдельным процессом.</p>')
    if view.backend_policy_admitted:
        out+='<p class="muted">Дополнение — ранее отсутствовавшие сведения; отсутствие предыдущих значений и разрешение проверяются при каждом запросе.</p>'
    else:out+='<p class="muted">Отдельный режим дополнения пока не подключён.</p>'
    if view.protected_policy_admitted:
        out+='<p class="muted">Замена — изменение уже существующих сведений, только после подтверждённой копии точной предыдущей версии.</p>'
    else:out+='<p class="muted">Отдельная проверка защищённой копии перед заменой не подключена.</p>'
    if view.readback is not None:
        r=view.readback
        if type(r) is MutationReadback and (r.record_kind,r.record_id,r.current_revision) in scope and (r.change_kind in ("CREATE","FILL_MISSING","NO_CHANGE") or view.protected_policy_admitted):
            out+=render_mutation_readback(r)
        else:out+='<p class="muted">Результат не совпадает с текущей карточкой; сохранение не подтверждено.</p>'
    return out

def field_hint(*,currently_missing,history_admitted=False):
    """A present UI fact vs a backend-admitted never-present value."""
    if type(currently_missing) is not bool or type(history_admitted) is not bool:
        raise ValueError("field eligibility")
    if not currently_missing:
        return "Существующее значение. Замена требует защищённой копии предыдущей версии."
    if history_admitted:
        return "Дополнение: отсутствие прежнего значения подтверждено реестром."
    return "Сейчас не заполнено. Отсутствие прежних значений ещё не подтверждено."
