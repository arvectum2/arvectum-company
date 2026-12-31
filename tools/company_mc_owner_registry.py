"""Optional owner-only registry UI protocol. No database, provider or live transport."""
from dataclasses import dataclass
from datetime import datetime,timezone
from typing import Protocol,Mapping
import hashlib,hmac,html,re,secrets
from urllib.parse import parse_qsl,urlsplit,urlencode

MAX_BODY=16384
TOKEN_SECONDS=900
ID=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}")
RANKING_ACTIONS={"RECORD_OWNER_PLACE","CLEAR_OWNER_PLACE","RECORD_COMPETITOR_WINNER_PRICE","CLEAR_COMPETITOR_WINNER_PRICE"}
ACTIONS={
    "tender":{"CREATE","ADD_MISSING","EDIT","RECORD_SUBMITTED","RETRACT_SUBMISSION","RECORD_DECISION","RECORD_OUTCOME","REQUEST_AWM_PREPARE","ARCHIVE","RESTORE"}|RANKING_ACTIONS,
    "contract":{"CREATE","EDIT","RECORD_PHASE","RECORD_SIGNATURE","ARCHIVE","RESTORE"},
}
LAWS={"44","223","OTHER","UNKNOWN"}
SERVICE_KINDS={"WEB_MAINTENANCE","OTHER","UNKNOWN"}
DECISIONS={"UNDECIDED","GO","NO_GO","DEFER"}
OUTCOMES={"PENDING","WON","LOST","SECOND_PLACE","REJECTED","CANCELLED","WITHDRAWN"}
PHASES={"PREPARATION","AWAIT_EXECUTION","EXECUTION","COMPLETED","ARCHIVED"}
SIGNED={"DRAFT","SIGNED","UNKNOWN"}
ACTIVATION={"NOT_REQUESTED","PENDING","ACTIVE","UNKNOWN"}
class FormError(ValueError):pass
class RegistryConflict(RuntimeError):pass

def need(ok,message="Некорректные данные формы."):
    if not ok:raise FormError(message)

def text(v,limit,required=False):
    need(type(v) is str and len(v.encode())<=limit and (not required or bool(v.strip()))
         and all(c.isprintable() or c in "\n\t" for c in v))
    return v.strip()

def opt(v,limit):return text(v,limit) or None

def amount(v):
    if not v:return None
    need(re.fullmatch(r"\d{1,13}(?:[.,]\d{1,2})?",v),"Укажите сумму в рублях и копейках.")
    a,_,b=v.replace(",",".").partition(".")
    return int(a)*100+int(b.ljust(2,"0") or "0")

def date(v):
    if not v:return None
    need(re.fullmatch(r"\d{4}-\d{2}-\d{2}",v),"Укажите дату.")
    try:return datetime.fromisoformat(v).date().isoformat()
    except ValueError:raise FormError("Некорректная дата.") from None

def safe_url(v):
    v=opt(v,1024)
    if v is None:return None
    u=urlsplit(v)
    need(u.scheme=="https" and bool(u.hostname) and not u.username and not u.password and not u.fragment
         and not any(c.isspace() for c in v),"Укажите ссылку HTTPS без токенов.")
    # No fetch. Do not accept common transient/signed credential parameters.
    deny={"token","access_token","signature","sig","key","password","x-amz-signature","x-amz-credential"}
    need(not any(k.lower() in deny for k,_ in parse_qsl(u.query,keep_blank_values=True)))
    return v

@dataclass(frozen=True)
class RegistryEvent:
    revision:int
    action:str
    recorded_at_utc:str|None
    reason:str=""
    provenance:str="OWNER_REPORTED"

@dataclass(frozen=True)
class TenderCard:
    deal_id:str
    revision:int
    title:str
    buyer:str
    source:str=""
    law:str="UNKNOWN"
    native_id:str="" # verified identity, never supplied by ordinary manual create
    lot_id:str=""
    reported_procedure_id:str=""
    service_kind:str="UNKNOWN"
    source_url:str|None=None
    reported_eis_url:str|None=None
    reported_etp_url:str|None=None
    nmc_kopecks:int|None=None
    offer_kopecks:int|None=None
    award_kopecks:int|None=None
    submitted_date:str|None=None
    submitted:bool=False
    submitted_instant:str|None=None
    decision:str="UNDECIDED"
    outcome:str="PENDING"
    outcome_date:str|None=None
    outcome_instant:str|None=None
    archived:bool=False
    archive_date:str|None=None
    awm_preparation_allowed:bool=False
    handoff_state:str="NOT_REQUESTED"
    handoff_contract_id:str|None=None
    reported_contract_state:str|None=None
    reported_contract_kopecks:int|None=None
    notes:str=""
    complaint_status:str=""
    history:tuple[RegistryEvent,...]=()
    native_authority_id:str=""
    native_namespace:str=""
    native_lot_id:str|None=None
    native_lot_confirmed:bool=False
    owner_place:int|None=None
    owner_place_evidence:object=None
    competitor_winner_kopecks:int|None=None
    competitor_winner_evidence:object=None
@dataclass(frozen=True)
class ContractCard:
    contract_id:str
    revision:int
    title:str
    customer:str
    linked_deal_id:str|None=None
    linked_lot_id:str|None=None
    number:str=""
    signed_date:str|None=None
    amount_kopecks:int|None=None
    start_date:str|None=None
    end_date:str|None=None
    phase:str="PREPARATION"
    signed_state:str="UNKNOWN"
    activation_state:str="NOT_REQUESTED"
    archive_date:str|None=None
    archived:bool=False
    notes:str=""
    history:tuple[RegistryEvent,...]=()
@dataclass(frozen=True)
class RegistrySnapshot:
    organization_label:str
    tenders:tuple[TenderCard,...]
    contracts:tuple[ContractCard,...]
    synthetic:bool=False
    contract_writable:bool=True
    projection_notice:str|None=None
    ranking_enabled:bool=False
@dataclass(frozen=True)
class RegistryQuery:
    search:str=""
    sort:str="default"
    direction:str="asc"
    archive:str="all"
    stage:str="all"

REGISTRY_SORTS={"default":"Исходный порядок","title":"Название","buyer":"Заказчик",
    "procedure":"Номер процедуры","nmc":"НМЦ","offer":"Предложение","award":"Цена результата",
    "submitted_date":"Дата подачи (по дню)","outcome_date":"Дата результата (по дню)",
    "decision":"Решение владельца","outcome":"Результат"}
RANKING_SORTS={"owner_place":"Место участника (со слов владельца)","competitor_winner":"Цена победителя/конкурента"}
REGISTRY_DIRECTIONS={"asc":"По возрастанию","desc":"По убыванию"}
REGISTRY_ARCHIVE={"all":"Включая архив","active":"Только активные карточки","archived":"Только архив"}
REGISTRY_STAGES={
    "all":"Все карточки","decision":"Требуют решения","prepare":"Подготовка к участию",
    "awaiting":"Поданы · ждём итог","won":"Выигранные","contracted":"Заключённые контракты",
    "lost":"Проигранные","other-result":"Другие исходы","deferred":"Отложенные",
    "no-go":"Не участвуем","archived":"Архив",
}

def parse_registry_query(raw,*,ranking_enabled=False):
    """Read-only strict query; never accept organization or mutation fields."""
    need(type(raw) is str and len(raw.encode("utf-8"))<=2048 and not re.search(r"%(?![0-9a-fA-F]{2})",raw))
    try:pairs=parse_qsl(raw,keep_blank_values=True,strict_parsing=True,encoding="utf-8",errors="strict",max_num_fields=5) if raw else []
    except (ValueError,UnicodeError):raise FormError("Некорректный поиск или сортировка.") from None
    f=dict(pairs);need(len(f)==len(pairs) and set(f)<={"q","sort","direction","archive","stage"})
    q=text(f.get("q",""),256);need(all(c.isprintable() for c in q))
    query=RegistryQuery(q,f.get("sort","default"),f.get("direction","asc"),f.get("archive","all"),f.get("stage","all"))
    need(query.sort in (REGISTRY_SORTS|RANKING_SORTS if ranking_enabled else REGISTRY_SORTS) and query.direction in REGISTRY_DIRECTIONS and query.archive in REGISTRY_ARCHIVE and query.stage in REGISTRY_STAGES)
    return query

def registry_tender_rows(rows,query,*,signed_deals=frozenset()):
    """Search and sort the complete admitted owner cohort; missing last in both directions.

    Dates are ordered by the reported calendar day, not by an invented time.
    Monetary values are the actual RUB minor units, not formatted strings.
    """
    need(type(query) is RegistryQuery and type(rows) is tuple and len(rows)<=1000)
    need(query.sort in REGISTRY_SORTS|RANKING_SORTS and query.direction in REGISTRY_DIRECTIONS and query.archive in REGISTRY_ARCHIVE and query.stage in REGISTRY_STAGES)
    terms=query.search.casefold().split()
    matched=[]
    for r in rows:
        need(type(r) is TenderCard)
        archived=bool(r.archived or r.archive_date)
        if (query.archive=="active" and archived) or (query.archive=="archived" and not archived):continue
        hay=" ".join(x or "" for x in (r.title,r.buyer,r.deal_id,r.native_id,r.native_authority_id,r.native_namespace,
            r.native_lot_id,r.reported_procedure_id,r.lot_id,r.source,r.source_url,r.reported_eis_url,r.reported_etp_url)).casefold()
        if all(term in hay for term in terms) and (query.stage=="all" or tender_stage(r,signed_deals)==query.stage):matched.append(r)
    if query.sort=="default":return tuple(matched)
    def day(raw):
        if not raw:return None
        try:return datetime.fromisoformat(raw).date().isoformat()
        except ValueError:raise FormError("Некорректная дата карточки.") from None
    def key(r):
        field=query.sort
        if field in RANKING_SORTS:
            from tools.company_mc_owner_result_evidence import normalize
            competitor=field=="competitor_winner"
            v=r.competitor_winner_kopecks if competitor else r.owner_place
            proof=r.competitor_winner_evidence if competitor else r.owner_place_evidence
            if type(v) is not int or not 1<=v<=(10**15 if competitor else 10**6):return None
            try:normalize(proof,competitor=competitor)
            except (ValueError,TypeError,KeyError,OverflowError):return None
            return v
        if field in ("nmc","offer","award"):
            v=getattr(r,field+"_kopecks");need(v is None or type(v) is int and v>=0);return v
        if field=="submitted_date":return day(r.submitted_date or r.submitted_instant)
        if field=="outcome_date":return day(r.outcome_date or r.outcome_instant)
        if field=="procedure":v=r.native_id or r.reported_procedure_id
        elif field=="decision":v=DEC_TEXT[r.decision]
        elif field=="outcome":v=tender_outcome_text(r)
        else:v=getattr(r,field)
        return v.casefold() if v else None
    known=[];unknown=[]
    for r in sorted(matched,key=lambda r:r.deal_id):
        k=key(r)
        (unknown if k is None else known).append((k,r))
    known.sort(key=lambda pair:pair[0],reverse=query.direction=="desc")
    return tuple(r for _,r in known+unknown)

@dataclass(frozen=True)
class RegistryCommand:
    entity:str
    action:str
    record_id:str|None
    expected_revision:int
    idempotency_key:str
    values:Mapping[str,object]
    owner_identity_sha256:str
    form_issued_at_utc:str|None=None
@dataclass(frozen=True)
class RegistryResult:
    record_id:str
    revision:int
    handoff_state:str|None=None
    mutation_readback:object=None
class RegistryService(Protocol):
    """Bound to an owner-admitted organization, not supplied by browser."""
    def snapshot(self)->RegistrySnapshot:...
    def execute(self,command:RegistryCommand)->RegistryResult:...

def issue(secret,entity,action,record_id,revision,now):
    idem=secrets.token_hex(16);expires=int(now.timestamp())+TOKEN_SECONDS
    msg="|".join((entity,action,record_id,str(revision),idem,str(expires)))
    mac=hmac.new(secret,msg.encode(),hashlib.sha256).hexdigest()
    return {"entity":entity,"action":action,"record_id":record_id,"expected_revision":str(revision),"idempotency_key":idem,"expires":str(expires),"csrf":mac}
COMMON={"entity","action","record_id","expected_revision","idempotency_key","expires","csrf"}
FIELDSETS={
 ("tender","CREATE"):{"title","buyer","source","law","reported_procedure_id","lot_id","source_url","reported_eis_url","reported_etp_url","service_kind","nmc","notes","complaint_status"},
 ("tender","EDIT"):{"title","buyer","source","lot_id","source_url","reported_eis_url","reported_etp_url","reported_procedure_id","service_kind","nmc","notes","complaint_status"},
 ("tender","RECORD_SUBMITTED"):{"offer","submitted_date","attest","reason"},
 ("tender","RECORD_DECISION"):{"decision","reason","attest"},
 ("tender","RECORD_OUTCOME"):{"outcome","outcome_date","award","reason","attest"},
 ("contract","CREATE"):{"title","customer","number","amount","start_date","end_date","signed_date","notes"},
 ("contract","EDIT"):{"title","customer","number","amount","start_date","end_date","signed_date","notes"},
 ("contract","RECORD_PHASE"):{"phase","reason","attest"},
 ("contract","RECORD_SIGNATURE"):{"signed_state","signed_date","reason","attest"},
}
def parse_command(body,secret,owner_hash,now,*,ranking_enabled=False,append_enabled=False):
    need(type(body) is bytes and 0<len(body)<=MAX_BODY)
    try:pairs=parse_qsl(body.decode("ascii"),encoding="utf-8",errors="strict",strict_parsing=True,keep_blank_values=True,max_num_fields=24)
    except (ValueError,UnicodeError):raise FormError() from None
    f=dict(pairs);need(len(f)==len(pairs) and COMMON<=set(f))
    entity,action,rid=f["entity"],f["action"],f["record_id"]
    need(entity in ACTIONS and action in ACTIONS[entity] and (rid=="" if action=="CREATE" else bool(ID.fullmatch(rid))))
    rev=f["expected_revision"];idem=f["idempotency_key"];expiry=f["expires"]
    need(re.fullmatch(r"\d{1,10}",rev) and (int(rev)==0 if action=="CREATE" else int(rev)>0)
         and re.fullmatch(r"[0-9a-f]{32}",idem) and re.fullmatch(r"\d{1,12}",expiry))
    need(int(now.timestamp())<=int(expiry)<=int(now.timestamp())+TOKEN_SECONDS,"Форма устарела, откройте заново.")
    msg="|".join((entity,action,rid,rev,idem,expiry))
    need(re.fullmatch(r"[0-9a-f]{64}",f["csrf"]) and hmac.compare_digest(hmac.new(secret,msg.encode(),hashlib.sha256).hexdigest(),f["csrf"]),"Подтверждение формы недействительно.")
    if action=="ADD_MISSING":
        need(entity=="tender" and append_enabled,"Режим дополнения не подключён.")
        allowed={"buyer","source","source_url","reported_eis_url","reported_etp_url","nmc","notes","reason"}
        need(set(f)-COMMON<=allowed)
        v={}
        for k in sorted((set(f)-COMMON)-{"reason"}):
            raw=f[k]
            if k=="nmc":
                val=amount(raw)
                if val is not None:need(val>0);v["nmc_kopecks"]=val
            elif k in {"source_url","reported_eis_url","reported_etp_url"}:
                val=safe_url(raw)
                if val is not None:v[k]=val
            else:
                val=text(raw,2048 if k=="notes" else 300)
                if val:v[k]=val
        need(bool(v),"Укажите хотя бы одно отсутствующее сведение.")
        v["reason"]=text(f.get("reason",""),2048) or "Дополнение владельцем"
        return RegistryCommand(entity,action,rid,int(rev),idem,v,owner_hash,datetime.fromtimestamp(int(expiry)-TOKEN_SECONDS,timezone.utc).isoformat())
    if action in RANKING_ACTIONS:
        need(entity=="tender" and ranking_enabled,"Рейтинг не подключён.")
        return _parse_ranking_form(f,entity,action,rid,int(rev),idem,owner_hash,int(expiry))
    fields=FIELDSETS.get((entity,action),{"reason","attest"})
    optional={"service_kind"} if entity=="tender" and action=="EDIT" else set()
    required=fields-optional
    need(required<=set(f)-COMMON<=fields)
    v={}
    for key in fields:
        if key in optional and key not in f:continue
        raw=f.get(key,"")
        if key in {"nmc","offer","award","amount"}:v[key+"_kopecks"]=amount(raw)
        elif key.endswith("_date"):v[key]=date(raw)
        elif key in {"source_url","reported_eis_url","reported_etp_url"}:v[key]=safe_url(raw)
        elif key in {"law","service_kind","decision","outcome","phase","signed_state"}:
            need(raw in {"law":LAWS,"service_kind":SERVICE_KINDS,"decision":DECISIONS,"outcome":OUTCOMES,"phase":PHASES,"signed_state":SIGNED}[key]);v[key]=raw
        elif key in {"attest","prepare_awm"}:
            need(raw in ("","1"))
            if key=="attest":need(raw=="1","Подтвердите ручную запись.")
            v[key]=raw=="1"
        else:v[key]=text(raw,2048 if key in {"notes","reason","complaint_status"} else 300,key=="reason" or (key=="title" and entity=="tender"))
    if action=="RECORD_SUBMITTED":v["submitted"]=True # owner-attested; unknown date/price stay null
    if action=="RECORD_PHASE":need(v["phase"]!="ARCHIVED")
    if entity=="contract" and action in ("CREATE","EDIT"):
        need(bool(v["title"] or v["customer"]),"Укажите название или заказчика.")
        need(not (v["start_date"] and v["end_date"]) or v["start_date"]<=v["end_date"],"Проверьте период договора.")
    return RegistryCommand(entity,action,rid or None,int(rev),idem,v,owner_hash,datetime.fromtimestamp(int(expiry)-TOKEN_SECONDS,timezone.utc).isoformat())

def _parse_ranking_form(f,entity,action,rid,revision,idem,owner_hash,expiry):
    from tools.company_mc_owner_result_evidence import evidence
    competitor=action in ("RECORD_COMPETITOR_WINNER_PRICE","CLEAR_COMPETITOR_WINNER_PRICE")
    clear=action in ("CLEAR_OWNER_PLACE","CLEAR_COMPETITOR_WINNER_PRICE")
    value_key="competitor_winner_kopecks" if competitor else "owner_place"
    proof_key="competitor_winner_evidence" if competitor else "owner_place_evidence"
    extra={"reason","attest"} if clear else {"reason","attest","ranking_value","evidence_stage","evidence_reference","evidence_revision","evidence_date","evidence_at"}
    need(set(f)==COMMON|extra and f["attest"]=="1","Подтвердите ручную запись результата.")
    reason=text(f["reason"],2048,True)
    if clear:value=None;proof=None
    else:
        if competitor:
            value=amount(f["ranking_value"]);need(type(value) is int and 1<=value<=10**15,"Цена победителя должна быть положительной.")
        else:
            need(bool(re.fullmatch(r"[1-9]\d{0,6}",f["ranking_value"])),"Место — положительное целое число.")
            value=int(f["ranking_value"]);need(value<=10**6)
        try:proof=evidence(f["evidence_stage"],f["evidence_reference"],f["evidence_revision"],f["evidence_date"],f["evidence_at"],competitor=competitor)
        except (ValueError,TypeError,OverflowError):raise FormError("Укажите основание и один формат даты результата.") from None
    return RegistryCommand(entity,action,rid,revision,idem,{"ranking":{value_key:value,proof_key:proof},"reason":reason,"attest":True},owner_hash,
        datetime.fromtimestamp(expiry-TOKEN_SECONDS,timezone.utc).isoformat())

def esc(v):return html.escape(str(v),quote=True)
def money(v):
    return "" if v is None else f"{v//100}.{v%100:02d}"
def input_field(k,label,v="",kind="text",required=False):
    return '<label>'+esc(label)+'<input name="'+k+'" type="'+kind+'" value="'+esc(v if v is not None else "")+'"'+(" required" if required else "")+'></label>'
def area(k,label,v=""):
    return '<label>'+esc(label)+'<textarea name="'+k+'" rows="2">'+esc(v)+'</textarea></label>'
def select(k,label,vals,v):
    return '<label>'+esc(label)+'<select name="'+k+'">'+''.join('<option value="'+esc(x)+'"'+(' selected' if x==v else '')+'>'+esc(y)+'</option>' for x,y in vals.items())+'</select></label>'
def check(k,label):
    return '<label class="check"><input type="checkbox" name="'+k+'" value="1">'+esc(label)+'</label>'
LAW_TEXT={"44":"44-ФЗ","223":"223-ФЗ","OTHER":"Иное","UNKNOWN":"Не указано"}
SERVICE_TEXT={"WEB_MAINTENANCE":"Обслуживание сайтов","OTHER":"Иная закупка","UNKNOWN":"Не определено"}
DEC_TEXT={"UNDECIDED":"Не решено","GO":"Участвовать","NO_GO":"Не участвовать","DEFER":"Отложено"}
OUT_TEXT={"PENDING":"Результат не зафиксирован","WON":"Выиграно","LOST":"Проиграно","SECOND_PLACE":"2-е место","REJECTED":"Отклонено","CANCELLED":"Отменено","WITHDRAWN":"Отозвано"}
PHASE_TEXT={"PREPARATION":"Подготовка","AWAIT_EXECUTION":"Ожидает исполнения","EXECUTION":"Исполнение","COMPLETED":"Завершён","ARCHIVED":"Архив"}
SIGNED_TEXT={"DRAFT":"Проект","SIGNED":"Подписан","UNKNOWN":"Не подтверждено"}
HANDOFF={"NOT_REQUESTED":"Не создано","PENDING":"Подготовка ожидает создания","CREATED":"Подготовка создана","FAILED":"Не удалось создать подготовку","REVOKED":"Запрос подготовки отменён","REVIEW_REQUIRED":"Подготовка требует сверки"}
_CSS="body{font:16px system-ui,sans-serif;background:#f3f5f9;margin:0;color:#172132}main,header{max-width:1100px;margin:auto;padding:1rem}a{color:#13599c}nav{display:flex;gap:1rem;flex-wrap:wrap}.card{background:white;border:1px solid #d8dde7;border-radius:12px;padding:1rem;margin:1rem 0}.fields{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:.75rem}label{display:flex;flex-direction:column;gap:.2rem;min-width:0}input,textarea,select,button{font:inherit;box-sizing:border-box;padding:.5rem;border:1px solid #aab4c4;border-radius:6px;max-width:100%;min-width:0}.check{display:block}.check input{margin-right:.4rem}button{margin:.7rem 0;background:#075da9;color:white;border:none;cursor:pointer}details{margin:.8rem 0}summary{cursor:pointer;font-weight:650}.muted{color:#536071}p{overflow-wrap:anywhere}@media(max-width:480px){.fields{grid-template-columns:minmax(0,1fr)}main,header{padding:.65rem}.card{padding:.75rem}}"
ACTION_TEXT={"CREATE":"Создание","EDIT":"Правка","RECORD_SUBMITTED":"Факт подачи","RETRACT_SUBMISSION":"Исправление факта подачи","REQUEST_AWM_PREPARE":"Запрос подготовки договора","WON_PREPARE":"Создание подготовки","LEGACY_IMPORT":"Перенос прежней записи","LINK_DEAL":"Подтверждённая связь с закупкой","RECORD_DECISION":"Решение","RECORD_OUTCOME":"Результат","RECORD_RANKING":"Место / цена победителя (со слов владельца)","RECORD_PHASE":"Фаза договора","RECORD_SIGNATURE":"Факт подписания","ARCHIVE":"Архивирование","RESTORE":"Восстановление"}
def history_section(events,revision):
    need(type(events) is tuple and len(events)<=100 and all(type(e) is RegistryEvent and type(e.revision) is int and 0<e.revision<=revision and e.action in ACTION_TEXT for e in events))
    if not events:return '<p class="muted">Подтверждённая история пока не передана.</p>'
    return '<details><summary>История изменений · '+str(len(events))+'</summary><ul>'+''.join('<li>'+esc(ACTION_TEXT[e.action])+' · версия '+str(e.revision)+' · '+esc(e.recorded_at_utc or "время не указано")+' · '+esc(e.provenance)+' — '+esc(e.reason)+'</li>' for e in events)+'</ul></details>'

def tender_scope(r):
    """Presentation only; no lifecycle mutation or submission inference."""
    return "submitted" if r.submitted else "no-go" if r.decision=="NO_GO" else "reviewed"

def _signed_contracts(contracts):
    # Only unarchived signed cards with a canonical link qualify. A historical
    # owner annotation on a tender is not such a relationship.
    found={}
    for c in contracts:
        if (type(c) is ContractCard and c.linked_deal_id and c.signed_state=="SIGNED"
                and c.phase in ("AWAIT_EXECUTION","EXECUTION","COMPLETED","PREPARATION")
                and not (c.archived or c.archive_date)):
            found.setdefault(c.linked_deal_id,[]).append(c.contract_id)
    return found


def tender_stage(r,signed_deals=frozenset()):
    """Exclusive workflow view; no recommendation or submission inferred."""
    need(type(r) is TenderCard and type(r.submitted) is bool and r.outcome in OUT_TEXT and r.decision in DEC_TEXT)
    if r.archived or r.archive_date:return "archived"
    if r.outcome=="WON":return "contracted" if r.deal_id in signed_deals else "won"
    if r.outcome in ("LOST","SECOND_PLACE"):return "lost"
    if r.outcome!="PENDING":return "other-result"
    if r.submitted:return "awaiting"
    return {"GO":"prepare","UNDECIDED":"decision","DEFER":"deferred","NO_GO":"no-go"}[r.decision]


_NEXT={
    "decision":"Изучить условия и записать решение владельца.",
    "prepare":"Проверить срок и документы; записать факт только после подачи.",
    "awaiting":"Проверить расписание торгов и официальный итог.",
    "won":"Сверить итог и проверить, нужен ли договор.",
    "contracted":"Открыть связанный договор и проверить его этап.",
    "lost":"Сверить результат с протоколом.",
    "other-result":"Сверить записанный исход и основание.",
    "deferred":"Вернуться к записи при появлении новых данных.",
    "no-go":"Решение не участвовать уже записано.",
    "archived":"Архивная карточка; восстановить только при необходимости.",
}


def _tender_reconciliation(r,signed_deals):
    return ((not r.submitted and any((r.submitted_date,r.submitted_instant,r.outcome in ("WON","SECOND_PLACE"))))
            or (r.submitted and r.decision=="NO_GO")
            or (r.deal_id in signed_deals and r.outcome!="WON"))


def _stage_link(query,stage):
    params={"q":query.search,"sort":query.sort,"direction":query.direction,"archive":query.archive,"stage":stage}
    return "/registry?"+urlencode(params)+"#tenders"


def _stage_nav(rows,query,signed_deals):
    counts=dict.fromkeys(REGISTRY_STAGES,0)
    counts["all"]=len(rows)
    for r in rows:counts[tender_stage(r,signed_deals)]+=1
    return '<nav class="registry-stage-nav" aria-label="Этапы участия">'+''.join(
        '<a href="'+esc(_stage_link(query,k))+'"'+(' aria-current="page"' if query.stage==k else '')+'>'
        +esc(label)+' · '+str(counts[k])+'</a>' for k,label in REGISTRY_STAGES.items())+'</nav>'


def tender_outcome_text(r):
    if r.outcome!="PENDING":return OUT_TEXT[r.outcome]
    if r.submitted:return "Ожидаем результат"
    if r.decision=="NO_GO":return "Не подавались / NO-GO"
    if r.decision=="UNDECIDED":return "Рассмотрено / решение не зафиксировано"
    if r.decision=="DEFER":return "Рассмотрено / отложено"
    return "Рассмотрено / решение участвовать; подача не зафиксирована"

_FILTER_CSS=(
    ".registry-stage-nav{gap:.4rem;margin:.8rem 0}"
    ".registry-stage-nav a{display:inline-block;padding:.4rem .65rem;border:1px solid #c3d4df;border-radius:.55rem;background:#fff;text-decoration:none;font-size:.9rem}"
    ".registry-stage-nav a[aria-current=page]{background:#13599c;color:#fff;border-color:#13599c}"
    ".registry-next{background:#eef5f8;border-left:3px solid #4c829d;padding:.55rem .7rem}"
    ".registry-followup{background:#fff3de;border-left:3px solid #b5843c;padding:.55rem .7rem}"
    ".registry-filter{display:inline-block;width:auto;margin:.3rem .1rem .3rem .7rem}"
    ".registry-filter-label{display:inline-block;cursor:pointer;margin:.4rem .3rem .4rem 0}"
    "#registry-submitted:checked~.registry-cards>article:not([data-scope=submitted]),"
    "#registry-reviewed:checked~.registry-cards>article:not([data-scope=reviewed]),"
    "#registry-no-go:checked~.registry-cards>article:not([data-scope=no-go]){display:none}"
)
def tender_filter_controls(rows):
    counts={k:sum(tender_scope(r)==k for r in rows) for k in ("submitted","reviewed","no-go")}
    groups=(("all","Все",len(rows)),("submitted","Поданные",counts["submitted"]),("reviewed","Рассмотренные без подачи",counts["reviewed"]),("no-go","NO-GO без подачи",counts["no-go"]))
    out=['<p class="muted">Быстрый фильтр реестра (включая архив). Категории считаются по факту подачи и решению владельца.</p>']
    for k,label,count in groups:
        out.append('<input class="registry-filter" type="radio" name="registry-filter" id="registry-'+k+'"'+(' checked' if k=="all" else '')+'><label class="registry-filter-label" for="registry-'+k+'">'+esc(label)+' ('+str(count)+')</label>')
    return ''.join(out)+'<div class="registry-cards">'

def render_registry(snapshot,secret,now,*,query=None,analysis_enabled=False,mutation_policy=None,append_enabled=False):
    need(type(snapshot) is RegistrySnapshot and type(snapshot.synthetic) is bool and len(snapshot.tenders)<=1000 and len(snapshot.contracts)<=1000)
    contract_ids={r.contract_id for r in snapshot.contracts if type(r) is ContractCard}
    tender_ids={r.deal_id for r in snapshot.tenders if type(r) is TenderCard}
    linked_contracts={}
    for c in snapshot.contracts:
        if type(c) is ContractCard and c.linked_deal_id:
            linked_contracts.setdefault(c.linked_deal_id,[]).append(c)
    signed_contracts=_signed_contracts(snapshot.contracts)
    signed_deals=frozenset(signed_contracts)
    def form(entity,action,record_id,rev,body,button):
        hidden=issue(secret,entity,action,record_id,rev,now)
        return '<form method="post" action="/registry">'+''.join('<input type="hidden" name="'+k+'" value="'+esc(v)+'">' for k,v in hidden.items())+'<div class="fields">'+body+'</div><button type="submit">'+esc(button)+'</button></form>'
    def attest():return check("attest","Подтверждаю, что это ручная запись владельца.")
    def reason():return area("reason","Основание / комментарий")
    def toggle(entity,rid,rev,arch):
        return form(entity,"RESTORE" if arch else "ARCHIVE",rid,rev,reason()+attest(),"Восстановить" if arch else "Архивировать (сохранить историю)")
    def edit_policy_hints(r):
        if mutation_policy is None:return ""
        from tools.company_mc_owner_mutation_policy import field_hint
        vals=(("Заказчик",r.buyer),("Источник",r.source),("Основная ссылка",r.source_url),
              ("ЕИС",r.reported_eis_url),("ЭТП",r.reported_etp_url),("НМЦ",r.nmc_kopecks),("Заметка",r.notes))
        missing=tuple(k for k,v in vals if v is None or v=="")
        existing=tuple(k for k,v in vals if v is not None and v!="")
        return ('<div class="muted"><p>Поля возможного дополнения (проверяется история): '+esc(", ".join(missing) or "нет пустых полей")+
            '.</p><p>'+esc(field_hint(currently_missing=True))+'</p><p>Поля, где возможна замена: '+
            esc(", ".join(existing) or "нет заполненных полей")+'. '+esc(field_hint(currently_missing=False))+'</p></div>')
    def missing_fields(r):
        if not append_enabled:return ""
        vals=(("buyer","Заказчик",r.buyer),("source","Источник",r.source),("source_url","Основная HTTPS-ссылка",r.source_url),
              ("reported_eis_url","Ссылка ЕИС",r.reported_eis_url),("reported_etp_url","Ссылка ЭТП",r.reported_etp_url),
              ("nmc","НМЦ, ₽",r.nmc_kopecks),("notes","Заметка",r.notes))
        body="".join(area(k,label) if k=="notes" else input_field(k,label,kind="url" if "url" in k else "text")
            for k,label,v in vals if v is None or v=="")
        if not body:return ""
        return '<details><summary>Добавить отсутствующие сведения</summary><p>Реестр проверит всю историю. Уже существовавшее значение не заменяется.</p>'+form("tender","ADD_MISSING",r.deal_id,r.revision,body+area("reason","Комментарий (необязательно)"),"Дополнить")+'</details>'
    def tender_fields(r=None):
        v=r or TenderCard("",0,"","")
        fields=input_field("title","Название",v.title,required=True)+input_field("buyer","Заказчик (если известен)",v.buyer)
        fields+=input_field("source","Источник (ручная отметка)",v.source)+input_field("lot_id","Номер лота (ручная отметка)",v.lot_id)
        if r is None:fields+=select("law","Закон / режим",LAW_TEXT,v.law)
        return fields+input_field("reported_procedure_id","Номер процедуры (ручная отметка)",v.reported_procedure_id)+(select("service_kind","Вид закупки",SERVICE_TEXT,v.service_kind) if v.outcome!="WON" else "")+input_field("source_url","Основная HTTPS-ссылка",v.source_url,"url")+input_field("reported_eis_url","Ссылка ЕИС (ручная)",v.reported_eis_url,"url")+input_field("reported_etp_url","Ссылка ЭТП (ручная)",v.reported_etp_url,"url")+input_field("nmc","НМЦ, ₽",money(v.nmc_kopecks))+area("notes","Заметка",v.notes)+area("complaint_status","Жалоба / статус жалобы (ручная отметка)",v.complaint_status)
    def ranking_detail(r,competitor):
        from tools.company_mc_owner_result_evidence import normalize,result_evidence_html,PLACEMENT_STAGES,COMPETITOR_STAGES
        value=r.competitor_winner_kopecks if competitor else r.owner_place
        raw=r.competitor_winner_evidence if competitor else r.owner_place_evidence
        label="Цена победителя / конкурента" if competitor else "Место участника"
        update="RECORD_COMPETITOR_WINNER_PRICE" if competitor else "RECORD_OWNER_PLACE"
        clear="CLEAR_COMPETITOR_WINNER_PRICE" if competitor else "CLEAR_OWNER_PLACE"
        try:proof=normalize(raw,competitor=competitor)
        except (ValueError,TypeError,KeyError,OverflowError):proof=None
        known=type(value) is int and 1<=value<=(10**15 if competitor else 10**6) and proof is not None
        shown=(money(value)+" ₽" if competitor else str(value)) if known else "не установлено"
        out='<p>'+esc(label)+': '+esc(shown)+'</p>'
        if known:out+=result_evidence_html(proof,competitor=competitor)
        elif value is not None:out+='<p class="muted">Подтверждённое основание доступно не было; значение не принято.</p>'
        if not (r.archived or r.archive_date):
            if competitor or r.submitted:
                v=proof or {}
                stages=COMPETITOR_STAGES if competitor else PLACEMENT_STAGES
                body=input_field("ranking_value",label+( " (₽)" if competitor else ""),money(value) if known and competitor else str(value) if known else "",required=True)
                body+=select("evidence_stage","Основание",stages,v.get("stage"))
                body+=input_field("evidence_reference","Ссылка HTTPS или точная ссылка на документ",v.get("reference"),required=True)
                body+=input_field("evidence_revision","Версия источника (если известна)",v.get("reported_source_revision"))
                body+=input_field("evidence_date","Дата результата (если известна)",v.get("result_date"),"date")
                body+=input_field("evidence_at","ИЛИ время результата ISO с часовым поясом (если известно)",v.get("result_at_utc"))
                out+='<details><summary>Записать / исправить: '+esc(label)+'</summary><p>Не изменяет результат участия или нашу цену. Факт сообщает владелец.</p>'+form("tender",update,r.deal_id,r.revision,body+reason()+attest(),"Сохранить отметку")+'</details>'
            if value is not None or raw is not None:
                out+='<details><summary>Очистить отметку: '+esc(label)+'</summary>'+form("tender",clear,r.deal_id,r.revision,reason()+attest(),"Очистить (сохранить историю)")+'</details>'
        return out
    def contract_fields(r=None):
        v=r or ContractCard("",0,"","")
        return input_field("title","Название",v.title)+input_field("customer","Заказчик (если известен)",v.customer)+input_field("number","Номер договора",v.number)+input_field("amount","Сумма договора, ₽",money(v.amount_kopecks))+input_field("start_date","Начало",v.start_date,"date")+input_field("end_date","Окончание",v.end_date,"date")+input_field("signed_date","Дата договора (если известна)",v.signed_date,"date")+area("notes","Заметка",v.notes)
    out=['<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Реестры AMC</title><style>'+_CSS+_FILTER_CSS+'</style></head><body><header><nav><a href="/">← AMC</a><a href="#tenders">Мои заявки</a><a href="#contracts">Договоры</a></nav><h1>Мои заявки и договоры</h1><p>'+esc(snapshot.organization_label)+'</p>']
    if snapshot.synthetic:out.append('<p><strong>Демонстрационный режим. Только тестовые карточки, не рабочая база.</strong></p>')
    if snapshot.projection_notice:
        need(snapshot.projection_notice in ("STALE_CANDIDATE","CONFLICT","BUSY","UNAVAILABLE","UNCONFIRMED_READBACK"))
        out.append('<p>Изменение сохранено в базе. Обновление панели AWM пока не подтверждено; запись остаётся в реестре.</p>')
    if mutation_policy is not None:
        from tools.company_mc_owner_mutation_policy import render_policy
        scope=tuple(("tender",r.deal_id,r.revision) for r in snapshot.tenders)+tuple(("contract",r.contract_id,r.revision) for r in snapshot.contracts)
        out.append(render_policy(mutation_policy,scope=scope))
    out.append('</header><main><section id="tenders"><h2>Мои заявки</h2><p>Ручной реестр участия. Автоматическая выдача DTR не меняет эти статусы.</p><div class="card"><details><summary>Добавить закупку</summary>'+form("tender","CREATE","",0,tender_fields(),"Добавить")+'</details></div>')
    need(all(type(r) is TenderCard and type(r.submitted) is bool for r in snapshot.tenders))
    query=RegistryQuery() if query is None else query
    need(type(snapshot.ranking_enabled) is bool and query.sort in (REGISTRY_SORTS|RANKING_SORTS if snapshot.ranking_enabled else REGISTRY_SORTS))
    rows=registry_tender_rows(snapshot.tenders,query,signed_deals=signed_deals)
    cohort=registry_tender_rows(snapshot.tenders,RegistryQuery(search=query.search,archive=query.archive))
    out.append('<nav aria-label="Источники и анализ"><a href="/#arvectum-tenders">Новые закупки из DTR</a>'+
        ('<a href="/registry/analysis">Карточки и качество анализа</a>' if analysis_enabled else '')+'</nav>')
    out.append(_stage_nav(cohort,query,signed_deals))
    out.append('<details'+(' open' if query.search or query.sort!="default" or query.archive!="all" else '')+
        '><summary>Поиск и сортировка</summary><form method="get" action="/registry"><div class="fields">'+input_field("q","Поиск: название, заказчик, номер, лот",query.search)+
        select("sort","Сортировать",REGISTRY_SORTS|RANKING_SORTS if snapshot.ranking_enabled else REGISTRY_SORTS,query.sort)+select("direction","Порядок",REGISTRY_DIRECTIONS,query.direction)+
        select("archive","Архив",REGISTRY_ARCHIVE,query.archive)+select("stage","Этап",REGISTRY_STAGES,query.stage)+'</div><button type="submit">Найти и сортировать</button> <a href="/registry">Сбросить</a></form></details>')
    out.append('<p class="muted">Найдено '+str(len(rows))+' из '+str(len(snapshot.tenders))+' карточек полного реестра. Неуказанные значения сортируются в конец.</p>')
    out.append(tender_filter_controls(rows) if query.stage=="all" else '<div class="registry-cards">')
    if not rows:out.append('<p class="muted">В реестре по этому фильтру карточек нет. Рынок этим не проверен.</p>')
    for r in rows:
        need(type(r) is TenderCard and ID.fullmatch(r.deal_id) and type(r.revision) is int and r.revision>0 and r.decision in DEC_TEXT and r.outcome in OUT_TEXT and r.handoff_state in HANDOFF)
        out.append('<article class="card" data-scope="'+tender_scope(r)+'" id="tender-'+esc(r.deal_id)+'"><h3>'+esc(r.title)+'</h3><p>'+esc(r.buyer)+' · '+esc(LAW_TEXT.get(r.law,"Режим не указан"))+' · '+esc(r.native_id or r.reported_procedure_id or "Ручная карточка")+'</p><p>НМЦ: '+esc(money(r.nmc_kopecks) or "не указана")+' ₽ · Предложение: '+esc(money(r.offer_kopecks) or "не указано")+' ₽ · '+esc(tender_outcome_text(r))+' · '+('Наша цена результата, ₽: ' if snapshot.ranking_enabled else 'Результат, ₽: ')+esc(money(r.award_kopecks) or "не указано")+'</p><p>Подача: '+esc((r.submitted_instant or r.submitted_date or "подана; дата не указана") if r.submitted else "не зафиксирована")+' · Решение: '+esc(DEC_TEXT[r.decision])+' · '+esc(HANDOFF[r.handoff_state])+'</p>')
        stage=tender_stage(r,signed_deals)
        if stage!="archived" and _tender_reconciliation(r,signed_deals):
            out.append('<p class="registry-followup"><strong>Сверить запись:</strong> отметки подачи, решения, результата или договора требуют проверки. Статусы не изменены.</p>')
        linked=linked_contracts.get(r.deal_id,())
        if stage=="won" and linked:
            # A canonical link is real even if the linked card is a draft or
            # archived. Keep separate the active-signed qualification.
            out.append('<p class="registry-followup"><strong>Договор связан; действующий подписанный договор не подтверждён.</strong> Сверьте этап существующего договора; не создавайте повторный договор.</p>')
        elif stage=="won" and r.reported_contract_state in ("SIGNED","EXECUTION"):
            # A historical attestation alone is not a canonical relationship.
            out.append('<p class="registry-followup"><strong>Связь с договором не подтверждена.</strong> В закупке есть историческая отметка о подписании или исполнении договора. Сначала <a href="#contracts">сверьте существующие договоры</a>; не создавайте повторный договор.</p>')
        else:
            out.append('<p class="registry-next"><strong>Дальше:</strong> '+esc(_NEXT[stage])+'</p>')
        if snapshot.ranking_enabled:out.append(ranking_detail(r,False)+ranking_detail(r,True))
        if analysis_enabled:
            out.append('<p><a href="/registry/analysis?'+esc(urlencode({"deal_id":r.deal_id}))+'">Анализ этой закупки</a></p>')
        for label,url in (("Источник",r.source_url),("ЕИС (ручная)",r.reported_eis_url),("ЭТП (ручная)",r.reported_etp_url)):
            if url:
                try:u=safe_url(url)
                except (FormError,ValueError):u=None
                if u:out.append('<p><a rel="noopener noreferrer" href="'+esc(u)+'">'+esc(label)+'</a></p>')
        linked_ids={c.contract_id for c in linked}
        if r.handoff_contract_id in contract_ids and r.handoff_contract_id not in linked_ids:
            out.append('<p><a href="#contract-'+esc(r.handoff_contract_id)+'">Открыть подготовку договора</a></p>')
        for c in linked:
            label="Открыть связанный договор"
            if c.archived or c.archive_date or c.phase=="ARCHIVED":label+=" (архив)"
            elif c.contract_id==r.handoff_contract_id and c.signed_state=="DRAFT":
                label="Открыть подготовку договора"
            elif c.contract_id not in signed_contracts.get(r.deal_id,()):
                label+=" ("+SIGNED_TEXT.get(c.signed_state,"Подписание неизвестно").lower()+")"
            out.append('<p><a href="#contract-'+esc(c.contract_id)+'">'+esc(label)+'</a></p>')
        if r.native_lot_confirmed:
            need(bool(r.native_authority_id and r.native_namespace and r.native_id))
            out.append('<p>Подтверждённая идентичность: '+esc(r.native_authority_id)+' / '+esc(r.native_namespace)+
                ' · лот: '+esc(r.native_lot_id if r.native_lot_id is not None else "без лота")+'.</p>')
        if r.source or r.lot_id:out.append('<p>Источник / лот (ручные отметки): '+esc(r.source or "не указан")+' · '+esc(r.lot_id or "не указан")+'</p>')
        if r.reported_contract_state:out.append('<p>Историческая отметка владельца о договоре: '+esc({"SIGNED":"подписан","EXECUTION":"исполнение"}.get(r.reported_contract_state,"не подтверждено"))+' · сумма: '+esc(money(r.reported_contract_kopecks) or "не указана")+' ₽. Это не фактическая карточка AWM.</p>')
        if r.complaint_status:out.append('<p>Жалоба (ручная отметка): '+esc(r.complaint_status)+'</p>')
        if r.archived or r.archive_date:out.append('<p>Архив: '+esc(r.archive_date or "дата не передана")+'</p>')
        else:
            out.append(missing_fields(r)+'<details><summary>Редактировать</summary>'+edit_policy_hints(r)+form("tender","EDIT",r.deal_id,r.revision,tender_fields(r),"Сохранить")+'</details>')
            out.append('<details><summary>Записать подачу</summary>'+form("tender","RECORD_SUBMITTED",r.deal_id,r.revision,input_field("offer","Фактическая цена, ₽ (если известна)",money(r.offer_kopecks))+input_field("submitted_date","Дата подачи (если известна)",r.submitted_date,"date")+reason()+attest(),"Сохранить факт подачи")+'</details>')
            if r.submitted and r.outcome=="PENDING":
                out.append('<details><summary>Исправить ошибочно записанную подачу</summary>'+form("tender","RETRACT_SUBMISSION",r.deal_id,r.revision,reason()+attest(),"Отозвать факт подачи в реестре")+'</details>')
            out.append('<details><summary>Решение об участии</summary>'+form("tender","RECORD_DECISION",r.deal_id,r.revision,select("decision","Решение",DEC_TEXT,r.decision)+reason()+attest(),"Сохранить решение")+'</details>')
            out.append('<details><summary>Записать результат</summary>'+form("tender","RECORD_OUTCOME",r.deal_id,r.revision,select("outcome","Результат",OUT_TEXT,r.outcome)+input_field("outcome_date","Дата результата (если известна)",r.outcome_date,"date")+input_field("award","Цена результата, ₽ (если известна)",money(r.award_kopecks))+reason()+attest(),"Сохранить результат")+'</details>')
        if not (r.archived or r.archive_date) and r.awm_preparation_allowed and r.outcome=="WON" and r.handoff_state in ("NOT_REQUESTED","REVOKED","FAILED"):
            out.append('<details><summary>Создать договор</summary><p>Создаётся только запрос подготовки AWM, мониторинг не запускается.</p>'+form("tender","REQUEST_AWM_PREPARE",r.deal_id,r.revision,reason()+attest(),"Создать договор")+'</details>')
        out.append(history_section(r.history,r.revision))
        out.append('<details><summary>Архив</summary>'+toggle("tender",r.deal_id,r.revision,r.archived or r.archive_date)+'</details></article>')
    out.append('</div></section><section id="contracts"><h2>Договоры</h2>')
    if snapshot.contract_writable:out.append('<div class="card"><details><summary>Добавить договор вручную</summary>'+form("contract","CREATE","",0,contract_fields(),"Создать договор")+'</details></div>')
    else:out.append('<p class="muted">Договорный реестр для этой организации не подключён.</p>')
    for r in snapshot.contracts:
        need(type(r) is ContractCard and ID.fullmatch(r.contract_id) and type(r.revision) is int and r.revision>0 and r.phase in PHASE_TEXT and r.signed_state in SIGNED_TEXT and r.activation_state in ACTIVATION)
        out.append('<article class="card" id="contract-'+esc(r.contract_id)+'"><h3>'+esc(r.title or "Договор без названия")+'</h3><p>'+esc(r.customer)+' · '+esc(r.number or "Номер не указан")+' · '+esc(PHASE_TEXT[r.phase])+' · '+esc(SIGNED_TEXT[r.signed_state])+'</p><p>Сумма: '+esc(money(r.amount_kopecks) or "не указана")+' ₽ · Связь с закупкой: '+esc(r.linked_deal_id or "нет")+'</p><p class="muted">Рабочий мониторинг задаётся отдельно в AWM. Этот реестр его не запускает.</p>')
        if r.linked_deal_id in tender_ids:
            # Use the complete, unfiltered registry route: a currently
            # filtered tender cohort may not contain the linked card.
            out.append('<p><a href="/registry#tender-'+esc(r.linked_deal_id)+'">Открыть связанную закупку</a></p>')
        elif r.linked_deal_id:
            out.append('<p class="registry-followup">Связь записана, но карточка закупки в доступном реестре не найдена.</p>')
        elif not (r.archived or r.archive_date):
            out.append('<p class="muted">Связь с закупкой не установлена. Если договор заключён по закупке, <a href="/registry?stage=won#tenders">сверьте выигранные закупки</a>. Для самостоятельного договора связь не требуется.</p>')
        if snapshot.contract_writable and not (r.archived or r.archive_date):
            out.append('<details><summary>Редактировать</summary>'+('<p class="muted">Договоры AWM имеют отдельный процесс. Новый режим защищённой замены закупок на них не распространяется.</p>' if mutation_policy is not None else "")+form("contract","EDIT",r.contract_id,r.revision,contract_fields(r),"Сохранить")+'</details>')
            out.append('<details><summary>Фаза договора</summary>'+form("contract","RECORD_PHASE",r.contract_id,r.revision,select("phase","Фаза",{k:v for k,v in PHASE_TEXT.items() if k!="ARCHIVED"},r.phase)+reason()+attest(),"Сохранить фазу")+'</details>')
            if r.signed_state!="SIGNED":
                out.append('<details><summary>Отметить подписание</summary>'+form("contract","RECORD_SIGNATURE",r.contract_id,r.revision,select("signed_state","Подписание",SIGNED_TEXT,r.signed_state)+input_field("signed_date","Дата (если известна)",r.signed_date,"date")+reason()+attest(),"Сохранить факт")+'</details>')
        out.append(history_section(r.history,r.revision))
        if snapshot.contract_writable:out.append('<details><summary>Архив</summary>'+toggle("contract",r.contract_id,r.revision,r.archived or r.archive_date)+'</details></article>')
    return ''.join(out)+'</section></main></body></html>'
