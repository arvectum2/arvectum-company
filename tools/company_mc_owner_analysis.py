"""Optional owner-bound analysis interface, independent of registry lifecycle.

The domain adapter supplies the approved catalog and typed snapshots. No database,
network, provider or auto-extraction in the UI. Default handler remains unchanged.
"""
from dataclasses import dataclass
from collections import Counter
from datetime import datetime, timezone, date as Date
from decimal import Decimal, InvalidOperation
from typing import Protocol
from urllib.parse import parse_qsl, urlencode, urlsplit
import hashlib,hmac,re,secrets,json,uuid,unicodedata
from tools.company_mc_owner_registry import esc, text, need, input_field, select, area, safe_url, FormError, RegistryConflict

PATH="/registry/analysis"
MAX_QUERY=12288
MAX_BODY=16384
TOKEN_SECONDS=900
MAX_FILTERS=8
MAX_COLUMNS=16
FIELD_ID=re.compile(r"[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*){1,3}")
RECORD_ID=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}")
STATES={"KNOWN":"Известно","UNKNOWN":"Не установлено","NOT_APPLICABLE":"Не применяется","CONFLICT":"Противоречие"}
COVERAGE_LABELS={"UNRECORDED":"Проверка не зафиксирована","NOT_REVIEWED":"Ещё не проверено",
    "REVIEWED_NOT_FOUND":"В проверенной документации не найдено","SOURCE_UNAVAILABLE":"Источник недоступен","REVIEW_PENDING":"Проверка ожидается","REVIEWED_FOUND":"Сведения найдены при проверке","QUALIFIED_CONDITION_FOUND":"Условие найдено, значение не установлено"}
CARD_VIEWS={"all":"Все поля",**STATES,**{k:v for k,v in COVERAGE_LABELS.items() if k!="REVIEWED_FOUND"}}
PROVENANCE_LABELS={"UNRECORDED":"Тип происхождения не установлен","SOURCE_UNCLEAR":"Источник не подтверждён","SOURCE_LINKED_UNCLASSIFIED":"Связано с источником; тип вывода не установлен","DIRECT_DOCUMENT_STATEMENT":"Указано в документации","ANALYTIC_DERIVATION":"Расчёт / аналитический вывод","OWNER_ATTESTED":"Подтверждено владельцем"}
ORIGINS={None:"Источник не установлен","DECLARED":"Документы / источник","INFERRED":"Аналитическая оценка","OWNER":"Ручная запись"}
OPS={"state":"Статус поля","eq":"Равно","contains":"Содержит","gte":"Не меньше","lte":"Не больше","in":"Одно из","between":"Между"}
KINDS={"TEXT","BOOLEAN","INTEGER","MONEY","DECIMAL","DURATION","DATE","DATETIME","ENUM","URL"}
# Catalog version is selected by the trusted deployment, never the browser.
DEFAULT_CATALOG_VERSION="1.1.0"
CATALOG_RELEASES={
    "1.1.0":(145,"d6be20c906b5acd4f74fcca6d56544430fa92fb85d90c16f8a24611f9cb70eeb"),
    "1.2.0":(175,"f170c8005753ee845edc63ae3f0d5212eedcec42be4077d55834f83ef00432a0"),
}
SIGNED_MONEY={"economics.margin","economics.profit_estimate"}
SIGNED_DECIMAL={"economics.profit_margin_pct","economics.return_on_cost_pct"}
PHASE2_CANONICAL_FIELDS={"economics.competitor_winner_price","decision.owner_place","decision.submitted",
    "decision.submitted_at","decision.submitted_date","decision.outcome_at","decision.outcome_date",
    "decision.contract_reported_state","economics.reported_contract_amount"}
PHASE2_AI_FIELDS={"economics.recommended_offer","economics.labor_estimate_hours","economics.labor_cost_model",
    "economics.tax_model_rate","economics.tax_model_amount","economics.profit_estimate","economics.profit_margin_pct",
    "economics.return_on_cost_pct","decision.profile_match","decision.recommendation_reason","decision.next_action"}
UNIT_LABELS={"signed_percent_revenue":"% выручки","signed_percent_cost":"% затрат","person_hours":"чел.-ч","rank":"место","percent":"%","days":"дн.","hours":"ч.","minutes":"мин."}
# A separate catalog is the authority, but these lifecycle facts can never be
# mutated from this screen even if an adapter labels them editable.
IMMUTABLE_FIELDS={"procedure.title","procedure.law","procedure.authority","procedure.namespace","procedure.number","procedure.lot_id","procedure.source_url","procedure.status","procedure.revision","customer.name","scope.service_kind","decision.ai_recommendation","decision.owner_decision","decision.owner_outcome","economics.offer","economics.award","economics.nmc"}

@dataclass(frozen=True)
class FieldSpec:
    field_id:str
    label:str
    group:str
    kind:str
    editable:bool=False
    repeatable:bool=False
    options:tuple[tuple[str,str],...]=()
    operators:tuple[str,...]=("state","eq")
    unit:str|None=None

@dataclass(frozen=True)
class Evidence:
    label:str
    observed_at_utc:str|None=None
    reference:str|None=None # display only; never fetched
    kind:str|None=None
    artifact_sha256:str|None=None
    ref_id:str|None=None
    source_revision:str|None=None
    locator:str|None=None

@dataclass(frozen=True)
class Provenance:
    state:str="UNRECORDED"
    source_traceability:str="UNRECORDED"
    legal_current_status:str="UNVERIFIED"
    owner_review:str="UNRECORDED"

@dataclass(frozen=True)
class Coverage:
    """Independent document-review provenance; never a typed field value."""
    state:str="UNRECORDED"
    source_revision:str|None=None
    reviewed_at_utc:str|None=None
    scope:str|None=None
    evidence:tuple[Evidence,...]=()
    condition_summary:str|None=None

@dataclass(frozen=True)
class Observation:
    state:str
    value:object=None
    origin:str|None=None
    as_of_utc:str|None=None
    source_revision:str|None=None
    evidence:tuple[Evidence,...]=()
    reason:str|None=None
    verification:str="UNVERIFIED"
    review_required:bool=True

@dataclass(frozen=True)
class FieldValue:
    field_id:str
    item_id:str|None
    extracted:tuple[Observation,...]
    owner_override:Observation|None
    effective:Observation
    canonical_evidence_state:str|None=None
    canonical_evidence:object=None
    coverage:Coverage|None=None
    provenance:Provenance|None=None

@dataclass(frozen=True)
class CardView:
    deal_id:str
    view:str

@dataclass(frozen=True)
class AnalysisCard:
    deal_id:str
    title:str
    buyer:str
    analysis_revision:int
    fields:tuple[FieldValue,...]
    synthetic:bool=False
    archived:bool=False
    catalog_version:str|None=None
    registry_revision:int|None=None
    coverage_revision:int|None=None
    coverage_receipts:int|None=None

@dataclass(frozen=True)
class Predicate:
    field_id:str
    operator:str
    value:object
    include_inferred:bool=False
    quick:str|None=None
    unit:str|None=None

@dataclass(frozen=True)
class AnalysisQuery:
    columns:tuple[str,...]
    predicates:tuple[Predicate,...]
    after_deal_id:str|None=None
    include_archived:bool=False
    sort_field_id:str|None=None
    sort_descending:bool=False
    sort_unit:str|None=None
    sort_currency:str|None=None

@dataclass(frozen=True)
class AnalysisPage:
    organization_label:str
    rows:tuple[AnalysisCard,...]
    matched_count:int
    after_deal_id:str|None
    next_after_deal_id:str|None=None
    page_size:int=40
    synthetic:bool=False
    catalog_version:str|None=None

@dataclass(frozen=True)
class AnalysisCommand:
    deal_id:str
    field_id:str
    item_id:str|None
    expected_revision:int
    idempotency_key:str
    operation:str
    state:str|None
    value:object
    reason:str
    owner_identity_sha256:str
    expected_registry_revision:int|None=None

@dataclass(frozen=True)
class AnalysisResult:
    deal_id:str
    analysis_revision:int
    mutation_readback:object=None

class AnalysisService(Protocol):
    """Scope is injected by the verified server; never selected by the browser."""
    def catalog(self)->tuple[FieldSpec,...]:...
    def search(self,query:AnalysisQuery)->AnalysisPage:...
    def get(self,deal_id:str)->AnalysisCard:...
    def execute(self,command:AnalysisCommand)->AnalysisResult:...

def editable(s):
    return s.editable and s.field_id not in IMMUTABLE_FIELDS|PHASE2_CANONICAL_FIELDS|PHASE2_AI_FIELDS

def specs_map(specs):
    need(type(specs) is tuple and 0<len(specs)<=500)
    out={}
    for s in specs:
        need(type(s) is FieldSpec and bool(FIELD_ID.fullmatch(s.field_id)) and s.field_id not in out)
        need(s.kind in KINDS and type(s.editable) is bool and type(s.repeatable) is bool)
        text(s.label,200,True);text(s.group,120,True)
        need(type(s.options) is tuple and len(s.options)<=250 and all(type(p) is tuple and len(p)==2 for p in s.options))
        opts=dict(s.options);need(len(opts)==len(s.options))
        for k,v in opts.items():text(k,200,True);text(v,200,True)
        need((s.kind=="ENUM")==bool(opts))
        allowed={"state","eq","in"}|({"contains"} if s.kind in {"TEXT","URL"} else set())|({"gte","lte","between"} if s.kind in {"INTEGER","MONEY","DECIMAL","DURATION","DATE","DATETIME"} else set())
        need(type(s.operators) is tuple and "state" in s.operators and len(set(s.operators))==len(s.operators) and set(s.operators)<=allowed)
        out[s.field_id]=s
    return out

ENUM_LABELS={"CUSTOMER":"Заказчик","CONTRACTOR":"Исполнитель","SHARED":"Совместно","THIRD_PARTY":"Третья сторона","NOT_REQUIRED":"Не требуется","REMOTE":"Дистанционно","ONSITE":"На месте","HYBRID":"Смешанно"}
ENUM_LABELS.update({"PUBLISHED_RANKING":"Опубликованный рейтинг","FINAL_PROTOCOL":"Итоговый протокол",
    "MATCH":"Соответствует профилю","CONDITIONAL":"Условно соответствует","OUT_OF_SCOPE":"Вне профиля",
    "INSUFFICIENT_EVIDENCE":"Недостаточно данных","PROPOSED":"Предложен","OWNER_APPROVED":"Одобрен владельцем",
    "SENT_ATTESTED":"Отправлен — отметка владельца","ANSWER_RECEIVED_ATTESTED":"Ответ получен — отметка владельца",
    "CLOSED":"Закрыт","LOW":"Низкий","MEDIUM":"Средний","HIGH":"Высокий","CRITICAL":"Критический","UNDECIDED":"Не принято","GO":"Участвовать","NO_GO":"Не участвовать","DEFER":"Отложено","PENDING":"Результат не установлен","WON":"Победа","LOST":"Проигрыш","SECOND_PLACE":"Второе место","WEB_MAINTENANCE":"Сопровождение сайта","REVIEW":"Требуется рассмотрение","NOT_RECOMMENDED":"Не рекомендовано","RECOMMENDED_FOR_OWNER_REVIEW":"Рекомендовано к рассмотрению","ANALYSIS_UNAVAILABLE":"Анализ недоступен","WORKING":"Рабочее время","CALENDAR":"Календарное время","ELAPSED":"Непрерывное время"})
QUICK_FIELDS=("hosting.responsibility","delivery.mode","delivery.region")
QUICK_PAYER="hosting_payer"
SORT_BASIS={
    "sla.urgent_response_minutes":"sla.response_time_basis","sla.ordinary_response_minutes":"sla.response_time_basis",
    "sla.urgent_resolution_minutes":"sla.resolution_time_basis","sla.ordinary_resolution_minutes":"sla.resolution_time_basis",
    "sla.acceptance_days":"sla.acceptance_time_basis","sla.reporting_interval_days":"sla.reporting_time_basis",
    "economics.billing_interval_days":"economics.billing_time_basis",
}
def catalog_specs(raw,expected_sha,*,catalog_version=DEFAULT_CATALOG_VERSION):
    need(catalog_version in CATALOG_RELEASES)
    field_count,pin=CATALOG_RELEASES[catalog_version]
    need(expected_sha==pin and type(raw) is bytes and len(raw)<=524288 and hashlib.sha256(raw).hexdigest()==expected_sha)
    def unique(pairs):
        d=dict(pairs);need(len(d)==len(pairs));return d
    v=json.loads(raw,object_pairs_hook=unique)
    need(v["schema"]=="ta.procurement-analysis-catalog/1" and set(v["storage_states"])==set(STATES) and v["catalog_version"]==catalog_version and v["field_count"]==len(v["fields"])==field_count)
    kinds={"text":"TEXT","id":"TEXT","uri":"URL","boolean":"BOOLEAN","integer":"INTEGER","decimal":"DECIMAL","enum":"ENUM","money":"MONEY","date":"DATE","datetime":"DATETIME"}
    out=[]
    for f in v["fields"]:
        options=tuple((a,ENUM_LABELS.get(a,a)) for a in f.get("values",()))
        need(f["cardinality"] in ("SCALAR","ITEM"))
        out.append(FieldSpec(f["id"],f["label_ru"],v["groups"][f["group"]],kinds[f["type"]],f["owner_editable"] and not f.get("canonical_projection") and not f.get("read_only_origin"),f["cardinality"]=="ITEM",options,tuple(f["filter_ops"]),f.get("unit")))
    result=tuple(out);specs_map(result);return result

def raw_pairs(raw,limit,fields):
    need(type(raw) is str and len(raw.encode())<=limit)
    try:return parse_qsl(raw,encoding="utf-8",errors="strict",strict_parsing=True,keep_blank_values=True,max_num_fields=fields)
    except (ValueError,UnicodeError):raise FormError() from None

def typed(s,raw):
    raw=text(raw,2048,True)
    if s.kind=="BOOLEAN":
        need(raw in ("true","false"),"Укажите да или нет.");return raw=="true"
    if s.kind in ("INTEGER","DURATION"):
        need(re.fullmatch(r"\d{1,19}" if s.unit=="rank" else r"\d{1,16}",raw),"Укажите целое неотрицательное число.")
        v=int(raw);need(s.unit!="day_of_month" or 1<=v<=31,"День месяца от 1 до 31.")
        need(s.unit!="rank" or 1<=v<=10**18,"Место — положительное целое число.");return v
    if s.kind=="MONEY":
        # Default RUB, explicit ISO-4217 currency accepted; no conversion.
        limit=16 if s.field_id in PHASE2_CANONICAL_FIELDS|PHASE2_AI_FIELDS else 13
        m=re.fullmatch(r"(-?\d{1,"+str(limit)+r"}(?:[.,]\d{1,2})?)(?: ([A-Z]{3}))?",raw)
        need(m and (not m[1].startswith("-") or s.field_id in SIGNED_MONEY),"Укажите сумму и валюту, например 60000 RUB.")
        z=m[1];sign=-1 if z.startswith("-") else 1;a,_,b=z.lstrip("-").replace(",",".").partition(".")
        minor=sign*(int(a)*100+int(b.ljust(2,"0") or "0"));need(abs(minor)<=10**18)
        return {"minor":minor,"currency":m[2] or "RUB"}
    if s.kind=="DECIMAL":
        pattern=(r"-?(?:0|[1-9]\d{0,17})(?:[.,]\d{1,6})?" if s.field_id in SIGNED_DECIMAL else
                 r"(?:0|[1-9]\d{0,17})(?:[.,]\d{1,6})?" if s.field_id in PHASE2_AI_FIELDS else r"\d{1,12}(?:[.,]\d{1,6})?")
        need(re.fullmatch(pattern,raw),"Укажите число.")
        v=Decimal(raw.replace(",","."))
        need(s.unit!="percent" or 0<=v<=100,"Процент — от 0 до 100.")
        if s.field_id in PHASE2_AI_FIELDS:
            if v==0:return "0"
            result=format(v,"f")
            return result.rstrip("0").rstrip(".") if "." in result else result
        return format(v,"f")
    if s.kind=="DATE":
        try:need(bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}",raw)));return Date.fromisoformat(raw).isoformat()
        except ValueError:raise FormError("Укажите дату.") from None
    if s.kind=="DATETIME":
        try:
            v=datetime.fromisoformat(raw);need(v.utcoffset() is not None,"Укажите часовой пояс.");return v.astimezone(timezone.utc).isoformat()
        except ValueError:raise FormError("Укажите дату, время и часовой пояс.") from None
    if s.kind=="ENUM":need(raw in dict(s.options),"Выберите значение из справочника.");return raw
    if s.kind=="URL":return safe_url(raw)
    return raw

def value_from_state(spec,state,raw):
    need(state in ("KNOWN","UNKNOWN","NOT_APPLICABLE"),"Противоречие определяется источниками.")
    if state=="KNOWN":return typed(spec,raw)
    need(not raw.strip(),"Для этого статуса значение должно быть пустым.")
    return None

def parse_query(raw,specs,*,coverage_enabled=False):
    sm=specs_map(specs)
    pairs=raw_pairs(raw,MAX_QUERY,MAX_COLUMNS+MAX_FILTERS*5+14) if raw else []
    columns=tuple(v for k,v in pairs if k=="column");rest=[(k,v) for k,v in pairs if k!="column"]
    f=dict(rest);need(len(f)==len(rest) and len(columns)<=MAX_COLUMNS and len(set(columns))==len(columns) and all(k in sm for k in columns))
    if not columns:
        columns=tuple(k for k in ("customer.region","delivery.mode","domain.responsibility","hosting.responsibility","economics.nmc") if k in sm)
        if not columns:columns=tuple(sm)[:4]
    if "deal_id" in f:
        need(set(f) in ({"deal_id"},{"deal_id","view"}) and len(pairs)==len(f) and bool(RECORD_ID.fullmatch(f["deal_id"])))
        if "view" not in f:return f["deal_id"]
        need(f["view"] in CARD_VIEWS);return CardView(f["deal_id"],f["view"])
    cursor=f.pop("after","");need(not cursor or bool(RECORD_ID.fullmatch(cursor)) and len(cursor)<=32);archive=f.pop("archived","");need(archive in ("","1"))
    predicates=[]
    for k in QUICK_FIELDS:
        raw=f.pop("quick."+k,"")
        if raw:
            need(k in sm and "eq" in sm[k].operators)
            predicates.append(Predicate(k,"eq",typed(sm[k],raw),False,k))
    payer=f.pop("quick."+QUICK_PAYER,"")
    if payer:
        need("cost_item.category" in sm and "cost_item.responsibility" in sm
             and sm["cost_item.category"].repeatable and sm["cost_item.responsibility"].repeatable
             and sm["cost_item.category"].group==sm["cost_item.responsibility"].group)
        # Two typed predicates on the SAME cost item; operational responsibility
        # hosting.responsibility is deliberately not a payment inference.
        predicates.append(Predicate("cost_item.category","eq",typed(sm["cost_item.category"],"HOSTING"),False,"hosting_payer_category"))
        predicates.append(Predicate("cost_item.responsibility","eq",typed(sm["cost_item.responsibility"],payer),False,QUICK_PAYER))
    for i in range(MAX_FILTERS):
        k=f.pop(f"field{i}","");op=f.pop(f"op{i}","");v=f.pop(f"value{i}","");inc=f.pop(f"inferred{i}","");need(inc in ("","1"));unit=text(f.pop(f"unit{i}",""),128) or None
        if not k:
            need(not v and unit is None);continue
        need(k in sm and (op in sm[k].operators or op=="coverage" and coverage_enabled),"Укажите допустимый оператор для поля.")
        if op=="coverage":
            need(v in COVERAGE_LABELS and not inc and unit is None,"Выберите статус проверки документации без единиц или предположений.");value=v
        elif op=="state":need(v in STATES,"Выберите точный статус поля.");value=v
        elif op in ("in","between"):
            parts=v.split(";");need(1<=len(parts)<=32 and (op!="between" or len(parts)==2))
            value=tuple(typed(sm[k],part) for part in parts)
        else:value=typed(sm[k],v)
        predicates.append(Predicate(k,op,value,inc=="1",None,unit))
    sort_field=f.pop("sort_field","") or None;direction=f.pop("sort_direction","asc")
    sort_unit=text(f.pop("sort_unit",""),128) or None;currency=f.pop("sort_currency","") or None
    need(direction in ("asc","desc"))
    if sort_field:
        need(sort_field in sm and not sm[sort_field].repeatable,"Сортировка только по одному скалярному полю.")
        spec=sm[sort_field]
        relative=SORT_BASIS.get(sort_field) or (spec.unit if spec.unit and "." in spec.unit else None)
        if relative:
            need(sort_unit is not None and relative in sm and sort_unit in dict(sm[relative].options),
                 "Укажите точную единицу или календарь сравнения.")
        elif sort_unit is not None:need(sort_unit==spec.unit,"Единица не соответствует полю.")
        if spec.kind=="MONEY":need(currency is not None and re.fullmatch(r"[A-Z]{3}",currency) is not None,"Для денежного поля укажите валюту.")
        else:need(currency is None,"Валюта допускается только для денежного поля.")
    else:need(direction=="asc" and sort_unit is None and currency is None,"Выберите поле сортировки.")
    need(not f)
    return AnalysisQuery(columns,tuple(predicates),cursor or None,archive=="1",sort_field,direction=="desc",sort_unit,currency)

def money_raw(v):
    n=v["minor"];a=abs(n);return ("-" if n<0 else "")+f"{a//100}.{a%100:02d} "+v["currency"]

def form_value(v,s):
    if v is None:return ""
    if s.kind=="BOOLEAN":return "true" if v is True else "false" if v is False else ""
    if s.kind=="MONEY":return money_raw(v) if isinstance(v,dict) and type(v.get("minor")) is int and isinstance(v.get("currency"),str) else ""
    return str(v)

def issue(secret,op,card,s,item_id,now,*,protected=False):
    need(op in ("SET_OVERRIDE","CLEAR_OVERRIDE","ADD_MISSING_OVERRIDE") and editable(s) and (op!="ADD_MISSING_OVERRIDE" or protected))
    idem=secrets.token_hex(16);expiry=int(now.timestamp())+TOKEN_SECONDS
    fields={"operation":op,"deal_id":card.deal_id,"field_id":s.field_id,"item_id":item_id or "",
            "expected_revision":str(card.analysis_revision),"idempotency_key":idem,"expires":str(expiry)}
    if protected:
        need(type(card.registry_revision) is int and card.registry_revision>0,"Версия закупки не установлена.")
        fields["expected_registry_revision"]=str(card.registry_revision)
    sig="|".join(fields.values())
    return dict(fields,csrf=hmac.new(secret,sig.encode(),hashlib.sha256).hexdigest())

CORE=("operation","deal_id","field_id","item_id","expected_revision","idempotency_key","expires")
def parse_command(body,secret,owner_hash,now,specs,*,protected=False):
    need(type(body) is bytes and 0<len(body)<=MAX_BODY)
    try:pairs=raw_pairs(body.decode("ascii"),MAX_BODY,16)
    except UnicodeError:raise FormError() from None
    fields=CORE+("expected_registry_revision",) if protected else CORE
    f=dict(pairs);need(len(f)==len(pairs) and set(fields)|{"csrf","reason"}<=set(f))
    op=f["operation"];need(op in ("SET_OVERRIDE","CLEAR_OVERRIDE","ADD_MISSING_OVERRIDE") and (op!="ADD_MISSING_OVERRIDE" or protected))
    need(set(f)==set(fields)|{"csrf","reason"}|({"state","value"} if op in ("SET_OVERRIDE","ADD_MISSING_OVERRIDE") else set()))
    sm=specs_map(specs);fid=f["field_id"];need(fid in sm and editable(sm[fid]),"Это поле нельзя менять здесь.")
    rid=f["deal_id"];item=f["item_id"];need(RECORD_ID.fullmatch(rid) and (bool(RECORD_ID.fullmatch(item)) if sm[fid].repeatable else not item))
    rev=f["expected_revision"];idem=f["idempotency_key"];exp=f["expires"]
    need(re.fullmatch(r"0|[1-9]\d{0,9}",rev) and re.fullmatch(r"[0-9a-f]{32}",idem) and re.fullmatch(r"\d{1,12}",exp))
    need(int(now.timestamp())<=int(exp)<=int(now.timestamp())+TOKEN_SECONDS,"Форма устарела.")
    if protected:need(re.fullmatch(r"[1-9]\d{0,9}",f["expected_registry_revision"]))
    sig="|".join(f[k] for k in fields)
    need(re.fullmatch(r"[0-9a-f]{64}",f["csrf"]) and hmac.compare_digest(hmac.new(secret,sig.encode(),hashlib.sha256).hexdigest(),f["csrf"]),"Подтверждение формы недействительно.")
    reason=text(f["reason"],1024,True)
    state=f.get("state");value=value_from_state(sm[fid],state,f["value"]) if op in ("SET_OVERRIDE","ADD_MISSING_OVERRIDE") else None
    if op=="ADD_MISSING_OVERRIDE":need(state in ("KNOWN","NOT_APPLICABLE"),"Укажите новое значение либо явно не применимо.")
    return AnalysisCommand(rid,fid,item or None,int(rev),idem,op,state,value,reason,owner_hash,int(f["expected_registry_revision"]) if protected else None)

def display(s,o):
    if o.state!="KNOWN":return STATES[o.state]
    v=o.value
    if s.kind=="BOOLEAN":need(type(v) is bool);return "Да" if v else "Нет"
    if s.kind=="MONEY":
        need(type(v) is dict and type(v.get("minor")) is int and isinstance(v.get("currency"),str))
        return money_raw(v)
    if s.kind=="ENUM":need(v in dict(s.options));return dict(s.options)[v]
    return str(v)+(" "+UNIT_LABELS.get(s.unit,s.unit) if s.unit else "")

def validate_coverage(c):
    if c is None:return Coverage()
    need(type(c) is Coverage and c.state in COVERAGE_LABELS and type(c.evidence) is tuple and len(c.evidence)<=16 and all(type(e) is Evidence for e in c.evidence))
    if c.source_revision is not None:need(type(c.source_revision) is str and re.fullmatch(r"[a-f0-9]{64}",c.source_revision) is not None)
    if c.reviewed_at_utc is not None:
        need(type(c.reviewed_at_utc) is str and datetime.fromisoformat(c.reviewed_at_utc).utcoffset() is not None)
    need(c.scope in (None,"NONE","QUALIFIED_DOCUMENT_PACKET","EXTERNAL_SOURCE_REQUIRED"))
    if c.evidence:
        need(all(e.kind in ("SOURCE_DOCUMENT","SOURCE_RECORD") and e.ref_id and e.source_revision==c.source_revision for e in c.evidence)
            and len({e.ref_id for e in c.evidence})==len(c.evidence))
    if c.state in ("REVIEWED_NOT_FOUND","REVIEWED_FOUND","QUALIFIED_CONDITION_FOUND"):
        need(c.source_revision is not None and c.reviewed_at_utc is not None and c.scope=="QUALIFIED_DOCUMENT_PACKET" and bool(c.evidence))
    # Legacy five-key snapshots can lack the reviewed condition wording.
    # New six-key domain payloads must supply it for the positive-condition state.
    if c.condition_summary is not None:
        v=c.condition_summary
        need(c.state=="QUALIFIED_CONDITION_FOUND" and type(v) is str and 0<len(v)<=512 and bool(v.strip())
             and not any(unicodedata.category(ch).startswith("C") for ch in v)
             and not any(x in v for x in ("<",">","://","\n","\t")) and len(v.encode("utf-8"))<=1024)
    if c.state in ("UNRECORDED","NOT_REVIEWED"):
        need(c.source_revision is None and c.reviewed_at_utc is None and not c.evidence and c.scope in (None,"NONE"))
    return c

def validate_provenance(p,c=None,o=None):
    if p is None:return Provenance()
    c=validate_coverage(c)
    need(type(p) is Provenance and p.state in PROVENANCE_LABELS and p.source_traceability in ("UNRECORDED","BOUND","UNRESOLVED")
        and p.legal_current_status=="UNVERIFIED" and p.owner_review in ("UNRECORDED","ATTESTED"))
    # A legacy source-link proof is independent of a document search receipt.
    # Validate the exact displayed effective source addresses; do not create
    # coverage or infer a direct statement from a bound original reference.
    legacy_bound=(c.state=="UNRECORDED" and not c.evidence and p.state=="SOURCE_LINKED_UNCLASSIFIED" and p.source_traceability=="BOUND")
    if legacy_bound:
        need(o is not None and type(o.source_revision) is str and re.fullmatch(r"[a-f0-9]{64}",o.source_revision) is not None
             and bool(o.evidence) and all(e.kind in ("SOURCE_DOCUMENT","SOURCE_RECORD") and e.source_revision==o.source_revision
                and type(e.artifact_sha256) is str and re.fullmatch(r"[a-f0-9]{64}",e.artifact_sha256) is not None
                and type(e.ref_id) is str and bool(e.ref_id) and type(e.locator) is str and bool(e.locator) and len(e.locator)<=512
                and not any(x in e.locator for x in ("\n","\t","://","\\","%")) and not e.locator.startswith("/") and ".." not in e.locator.split("/")
                for e in o.evidence) and len({e.ref_id for e in o.evidence})==len(o.evidence))
    else:need((p.source_traceability=="BOUND")==bool(c.evidence))
    if p.state=="DIRECT_DOCUMENT_STATEMENT":need(c.state=="REVIEWED_FOUND" and o is not None and o.state in ("KNOWN","NOT_APPLICABLE") and p.source_traceability=="BOUND")
    if p.state=="ANALYTIC_DERIVATION":need(o is not None and o.state=="KNOWN")
    if p.state=="OWNER_ATTESTED":need(p.owner_review=="ATTESTED")
    else:need(p.owner_review=="UNRECORDED")
    if p.state=="SOURCE_LINKED_UNCLASSIFIED":need(p.source_traceability=="BOUND")
    if p.state=="SOURCE_UNCLEAR":need(p.source_traceability=="UNRESOLVED" and not c.evidence)
    return p

def validate_card(card,sm):
    need(type(card) is AnalysisCard and bool(RECORD_ID.fullmatch(card.deal_id)) and type(card.analysis_revision) is int and card.analysis_revision>=0 and len(card.fields)<=5000 and type(card.synthetic) is bool and type(card.archived) is bool)
    if card.coverage_revision is not None or card.coverage_receipts is not None:
        need(type(card.coverage_revision) is int and type(card.coverage_receipts) is int and 0<=card.coverage_revision<=card.coverage_receipts)
    text(card.title,4096,True);text(card.buyer,4096)
    fields={}
    for f in card.fields:
        need(type(f) is FieldValue and f.field_id in sm)
        s=sm[f.field_id];key=(f.field_id,f.item_id)
        need(key not in fields and (f.item_id is not None and bool(RECORD_ID.fullmatch(f.item_id)) if s.repeatable else f.item_id is None))
        c=validate_coverage(f.coverage)
        if c.state in ("REVIEWED_NOT_FOUND","QUALIFIED_CONDITION_FOUND"):need(f.effective.state=="UNKNOWN")
        if c.state=="REVIEWED_FOUND":need(f.effective.state in ("KNOWN","NOT_APPLICABLE"))
        validate_provenance(f.provenance,c,f.effective)
        need(type(f.extracted) is tuple and len(f.extracted)<=64)
        for o in (*f.extracted,f.owner_override,f.effective):
            if o is None:continue
            need(type(o) is Observation and o.state in STATES and o.origin in ORIGINS and ((o.state=="KNOWN")==(o.value is not None)))
            if o is f.owner_override:need(o.origin=="OWNER")
            need(o.verification in ("VERIFIED","UNVERIFIED") and type(o.review_required) is bool)
            if o.state=="KNOWN":display(s,o)
            need(type(o.evidence) is tuple and len(o.evidence)<=1024 and all(type(e) is Evidence for e in o.evidence))
        if f.field_id in ("decision.owner_place","economics.competitor_winner_price"):
            from tools.company_mc_owner_result_evidence import normalize
            if f.canonical_evidence_state=="OWNER_ATTESTED_NOT_VERIFIED":
                proof=normalize(f.canonical_evidence,competitor=f.field_id=="economics.competitor_winner_price")
                need(f.effective.state=="KNOWN" and f.effective.origin=="OWNER" and f.effective.verification=="UNVERIFIED" and f.effective.review_required)
                actual=f.effective.as_of_utc
                if proof["result_at_utc"]:
                    need(type(actual) is str and datetime.fromisoformat(actual).utcoffset() is not None
                        and datetime.fromisoformat(actual)==datetime.fromisoformat(proof["result_at_utc"]))
                else:need(actual is None)
                value=f.effective.value
                if f.field_id=="economics.competitor_winner_price":
                    need(type(value) is dict and set(value)=={"minor","currency"} and value["currency"]=="RUB" and type(value["minor"]) is int and 1<=value["minor"]<=10**15)
                else:need(type(value) is int and 1<=value<=10**6)
            else:
                need(f.canonical_evidence_state in (None,"MISSING_OR_INVALID_OWNER_ATTESTATION") and f.canonical_evidence is None
                    and f.effective.state=="UNKNOWN")
        else:need(f.canonical_evidence_state is None and f.canonical_evidence is None)
        fields[key]=f
    return fields

def query_url(q,cursor=None):
    p=[("column",c) for c in q.columns]
    def raw(v):
        if isinstance(v,dict):return money_raw(v)
        if type(v) is bool:return "true" if v else "false"
        if isinstance(v,tuple):return ";".join(raw(a) for a in v)
        return str(v)
    i=0
    for f in q.predicates:
        if f.quick:
            if f.quick!="hosting_payer_category":p.append(("quick."+f.quick,raw(f.value)))
            continue
        p.extend(((f"field{i}",f.field_id),(f"op{i}",f.operator),(f"value{i}",raw(f.value))))
        if f.include_inferred:p.append((f"inferred{i}","1"))
        if f.unit:p.append((f"unit{i}",f.unit))
        i+=1
    if cursor:p.append(("after",cursor))
    if q.include_archived:p.append(("archived","1"))
    if q.sort_field_id:
        p.extend((("sort_field",q.sort_field_id),("sort_direction","desc" if q.sort_descending else "asc")))
        if q.sort_unit:p.append(("sort_unit",q.sort_unit))
        if q.sort_currency:p.append(("sort_currency",q.sort_currency))
    return PATH+"?"+urlencode(p)

CSS="""body{font:16px system-ui,sans-serif;color:#192332;background:#f3f5f9;margin:0}header,main{max-width:1320px;margin:auto;padding:1rem}a{color:#125c9d}nav{display:flex;gap:1rem;flex-wrap:wrap}h1,h2{margin:.6em 0}.card{background:#fff;border:1px solid #d7dfeb;border-radius:12px;padding:1rem;margin:.7rem 0}.filters{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:.45rem;align-items:end}.columns{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:.35rem;max-height:20rem;overflow:auto}label{display:flex;flex-direction:column;gap:.2rem;min-width:0}.inline{display:flex;flex-direction:row;align-items:start;gap:.4rem}input,select,textarea,button{font:inherit;padding:.48rem;border:1px solid #abb8c8;border-radius:6px;box-sizing:border-box;width:100%;min-width:0}input[type=checkbox]{width:auto}button{background:#075f9e;color:white;border:0;width:auto;margin:.6rem 0;padding:.65rem 1rem}details>summary{cursor:pointer;font-weight:650}details{margin:.75rem 0}.scroll{overflow:auto}table{border-collapse:collapse;width:100%;background:#fff}th,td{padding:.65rem;border-bottom:1px solid #dbe2eb;text-align:left;vertical-align:top;min-width:130px;overflow-wrap:anywhere}th:first-child{min-width:220px}.meta{font-size:.83rem;color:#526173}.tag{display:inline-block;border-radius:6px;background:#e9eff6;padding:.2rem .45rem;margin:.1rem 0}.tag-known{background:#e3f1e9;color:#155b34}.tag-review{background:#fff0cb;color:#815500}.tag-owner{background:#e4edf9;color:#264d84}.tag-conflict{background:#fff0cb;color:#815500}.tag-unknown{background:#eceff2;color:#49515b}.tag-no{background:#e5eaf0;color:#344155}.field{display:grid;grid-template-columns:minmax(130px,1fr) minmax(180px,2fr);gap:.6rem;padding:.65rem 0;border-top:1px solid #e1e6ee}.field form{margin:.5rem 0}.analysis-summary nav{gap:.4rem}.analysis-summary nav a{padding:.35rem .55rem;border:1px solid #c8d4e0;border-radius:6px;text-decoration:none;font-size:.88rem}.analysis-summary nav a[aria-current=true]{background:#e4edf9;border-color:#8aa9cd;font-weight:650}.summary-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(175px,1fr));gap:.6rem;margin:.4rem 0}.summary-grid>div{padding:.6rem;background:#f3f5f9;border-radius:8px;overflow-wrap:anywhere}.summary-grid dt{font-size:.85rem;color:#526173}.summary-grid dd{margin:.3rem 0 0;font-weight:600}.summary-grid small{font-size:.8rem;color:#526173;font-weight:400}.muted{color:#526173}.groups{max-width:940px}.error{color:#9c3030}p{overflow-wrap:anywhere}@media(max-width:600px){main,header{padding:.6rem}.card{padding:.7rem}.filters{grid-template-columns:minmax(0,1fr)}.columns{grid-template-columns:minmax(0,1fr)}.scroll{overflow:visible}table,tbody,tr,td{display:block;width:auto;min-width:0}thead{display:none}tr{border:1px solid #d7dfeb;border-radius:10px;margin:.7rem 0;padding:.35rem}.field{grid-template-columns:minmax(0,1fr)}td{min-width:0;padding:.5rem;display:grid;grid-template-columns:minmax(95px,1fr) minmax(0,1.5fr);gap:.4rem}td::before{content:attr(data-label);font-weight:650;color:#526173}td:first-child{display:block}td:first-child::before{display:none}td:last-child{border-bottom:0}}"""

def html_start(title):
    return '<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+esc(title)+'</title><style>'+CSS+'</style><body><header><nav><a href="/">← AMC</a><a href="/registry">Мои заявки и договоры</a><a href="'+PATH+'">Анализ закупок</a></nav><h1>'+esc(title)+'</h1></header><main>'

def option_field(sm,chosen):
    out=['<option value="">— Без условия —</option>'];group=None
    for s in sm.values():
        if group!=s.group:
            if group is not None:out.append('</optgroup>')
            group=s.group;out.append('<optgroup label="'+esc(group)+'">')
        out.append('<option value="'+esc(s.field_id)+'"'+(' selected' if chosen==s.field_id else '')+'>'+esc(s.label)+'</option>')
    if group is not None:out.append('</optgroup>')
    return ''.join(out)

def filter_form(q,sm,*,coverage_enabled=False):
    out=['<form method="get" action="'+PATH+'"><div class="card"><h2>Фильтры</h2><p class="muted">Все условия одновременно. Для статуса выберите «Статус поля»: KNOWN, UNKNOWN, NOT_APPLICABLE или CONFLICT. Для значения вводите точное значение из справочника; да=true, нет=false. Неустановленные данные не равны «нет».</p>']
    if coverage_enabled:out.append('<p class="muted">Проверку документации фильтруйте отдельно от значения. Не найдено в проверенном комплекте не означает «нет».</p>')
    quick={p.quick:p for p in q.predicates if p.quick}
    out.append('<div class="filters">')
    for k in QUICK_FIELDS:
        if k not in sm:continue
        s=sm[k];v=form_value(quick[k].value,s) if k in quick else ""
        if s.kind=="ENUM":out.append(select("quick."+k,s.label,{"":"Любое",**dict(s.options)},v))
        else:out.append(input_field("quick."+k,s.label,v))
    if "cost_item.responsibility" in sm and "cost_item.category" in sm:
        sp=sm["cost_item.responsibility"];v=quick.get(QUICK_PAYER)
        out.append(select("quick."+QUICK_PAYER,"Хостинг за чей счёт",{"":"Любой",**dict(sp.options)},form_value(v.value,sp) if v else ""))
    out.append('</div><details'+(' open' if any(not p.quick for p in q.predicates) else '')+'><summary>Расширенные независимые фильтры</summary><p class="meta">Для нескольких значений и диапазонов используйте точку с запятой. Условия одного повторяемого раздела относятся к одной позиции.</p>')
    options={**STATES,"true":"Да","false":"Нет"}
    if coverage_enabled:options.update(COVERAGE_LABELS)
    for s in sm.values():options.update(dict(s.options))
    out.append('<datalist id="analysis-values">'+''.join('<option value="'+esc(k)+'" label="'+esc(v)+'"></option>' for k,v in options.items())+'</datalist>')
    active=[p for p in q.predicates if not p.quick]
    for i in range(MAX_FILTERS):
        p=active[i] if i<len(active) else None
        raw=(";".join(form_value(a,sm[p.field_id]) for a in p.value) if p and isinstance(p.value,tuple) else form_value(p.value,sm[p.field_id])) if p and p.operator not in ("state","coverage") else p.value if p else ""
        out.append('<div class="filters"><label>Поле '+str(i+1)+'<select name="field'+str(i)+'">'+option_field(sm,p.field_id if p else "")+'</select></label>'+select("op"+str(i),"Оператор",OPS|({"coverage":"Проверка документации"} if coverage_enabled else {}),p.operator if p else "eq")+input_field("value"+str(i),"Значение / статус",raw).replace('<input ','<input list="analysis-values" ',1)+'</div>'+input_field("unit"+str(i),"Единица/календарь (для связанного поля)",p.unit if p else "")+'<label class="inline"><input type="checkbox" name="inferred'+str(i)+'" value="1"'+(' checked' if p and p.include_inferred else '')+'>Разрешить аналитические предположения</label>')
    out.append('</details><label class="inline"><input type="checkbox" name="archived" value="1"'+(' checked' if q.include_archived else '')+'>Включить архив</label>')
    sort_choices={"":"Исходный порядок",**{s.field_id:s.group+" · "+s.label for s in sm.values() if not s.repeatable}}
    out.append('<h3>Сортировка всей отфильтрованной выборки</h3><div class="filters">'+
        select("sort_field","Поле сортировки",sort_choices,q.sort_field_id or "")+
        select("sort_direction","Порядок",{"asc":"По возрастанию","desc":"По убыванию"},"desc" if q.sort_descending else "asc")+
        input_field("sort_unit","Единица / календарь (если поле требует)",q.sort_unit or "")+
        input_field("sort_currency","Валюта денежного поля (например RUB)",q.sort_currency or "")+
        '</div><p class="meta">Неустановленные, спорные и несопоставимые значения остаются в конце. Сортировка выполняется на всей выборке до разбиения на страницы.</p>')
    out.append('<details><summary>Столбцы ('+str(len(q.columns))+' выбрано, максимум '+str(MAX_COLUMNS)+')</summary><div class="columns">')
    for s in sm.values():
        out.append('<label class="inline"><input type="checkbox" name="column" value="'+esc(s.field_id)+'"'+(' checked' if s.field_id in q.columns else '')+'>'+esc(s.group+" · "+s.label)+'</label>')
    out.append('</div></details><button>Применить</button> <a href="'+PATH+'">Сбросить</a></div></form>')
    return ''.join(out)

def _provenance_caption(s,o,c,p):
    if p.state=="SOURCE_LINKED_UNCLASSIFIED":
        return "Сведения со ссылкой на документ" if any(e.kind=="SOURCE_DOCUMENT" for e in (*o.evidence,*c.evidence)) else "Сведения со ссылкой на источник"
    if p.state!="UNRECORDED":return PROVENANCE_LABELS[p.state]
    if o.origin=="OWNER":return "Ручная запись"
    evidence=(*o.evidence,*c.evidence)
    if any(e.kind=="SOURCE_DOCUMENT" for e in evidence):return "Сведения со ссылкой на документ"
    if evidence:return "Сведения со ссылкой на источник"
    if s.field_id in IMMUTABLE_FIELDS|PHASE2_CANONICAL_FIELDS:return "Из реестра"
    return "Происхождение не уточнено"

def cell(s,o,coverage=None,provenance=None,*,technical=False):
    c=validate_coverage(coverage);p=validate_provenance(provenance,c,o);tone=o.state.lower()
    checked=o.verification=="VERIFIED" and not o.review_required
    if o.state=="UNKNOWN":
        label=COVERAGE_LABELS[c.state]
    elif o.state=="NOT_APPLICABLE":
        label="Условие не применяется"
        if p.state!="UNRECORDED":label+=" · "+PROVENANCE_LABELS[p.state]
    elif o.state=="CONFLICT":
        label="Источники противоречат друг другу"
    else:
        label=_provenance_caption(s,o,c,p)
        if checked:label+=" · сверено"
    if o.state=="KNOWN":
        if o.review_required or (o.origin!="OWNER" and o.verification!="VERIFIED"):tone="review"
        elif o.origin=="OWNER":tone="owner"
    if technical:
        label=ORIGINS[o.origin]+" · "+("проверено" if checked else "независимо не проверено")
        if o.as_of_utc:label+=" · "+o.as_of_utc
    detail=""
    if o.state=="UNKNOWN" and c.state=="QUALIFIED_CONDITION_FOUND" and c.condition_summary is not None and not technical:
        detail='<p class="meta">Найденное условие (не значение поля): '+esc(c.condition_summary)+'</p>'
    return '<span class="tag tag-'+esc(tone)+'">'+esc(display(s,o))+'</span><div class="meta">'+esc(label)+'</div>'+detail

def coverage_detail(c,p=None,o=None):
    c=validate_coverage(c);p=validate_provenance(p,c,o)
    if c.state=="UNRECORDED" and p.state=="UNRECORDED":return ""
    out=['<details><summary>Проверка документации: '+esc(COVERAGE_LABELS[c.state])+'</summary>']
    if p.state!="UNRECORDED":out.append('<p>Происхождение: '+esc(PROVENANCE_LABELS[p.state])+'</p><p class="meta">Текущая юридическая актуальность не проверена.</p>')
    if c.scope and c.scope!="NONE":out.append('<p>Объём: '+esc({"QUALIFIED_DOCUMENT_PACKET":"Проверенный комплект документов","EXTERNAL_SOURCE_REQUIRED":"Необходим внешний источник"}[c.scope])+'</p>')
    if c.reviewed_at_utc:out.append('<p class="meta">Дата проверки: '+esc(c.reviewed_at_utc)+'</p>')
    if c.source_revision:out.append('<p class="meta">Версия источника: '+esc(c.source_revision)+'</p>')
    if c.evidence:
        out.append('<ul>')
        for e in c.evidence[:32]:
            out.append('<li>'+esc({"SOURCE_DOCUMENT":"Документ","SOURCE_RECORD":"Запись источника","OWNER_ATTESTATION":"Отметка владельца","DERIVATION":"Основание вывода"}.get(e.kind,e.label))+((' · '+esc(e.reference)) if e.reference else '')+'</li>')
        out.append('</ul>')
        if len(c.evidence)>32:out.append('<p class="meta">Показаны первые 32 основания из '+str(len(c.evidence))+'.</p>')
    return ''.join(out)+'</details>'

def render_page(page,q,specs,*,coverage_enabled=False):
    sm=specs_map(specs)
    need(type(page) is AnalysisPage and page.after_deal_id==q.after_deal_id and type(page.matched_count) is int and page.matched_count>=0 and 1<=page.page_size<=100 and len(page.rows)<=page.page_size and page.matched_count>=len(page.rows))
    out=[html_start("Анализ закупок"),'<p>'+esc(page.organization_label)+'</p>']
    if page.catalog_version is not None:
        need(page.catalog_version in CATALOG_RELEASES and CATALOG_RELEASES[page.catalog_version][0]==len(specs))
        out.append('<p class="meta">Каталог '+esc(page.catalog_version)+' · '+str(len(specs))+' полей</p>')
    if page.synthetic:out.append('<p class="error">ДЕМОНСТРАЦИЯ · синтетические карточки, не рабочая база.</p>')
    out += [filter_form(q,sm,coverage_enabled=coverage_enabled),'<p class="muted">Выводы по источникам не означают независимую проверку или текущий юридический статус закупки.</p>','<p><strong>'+('Осталось после предыдущей страницы: ' if q.after_deal_id else 'Найдено: ')+str(page.matched_count)+'</strong> · статус участия и договоры отдельно в реестре.</p><div class="scroll"><table><thead><tr><th>Закупка / заказчик</th>']
    for k in q.columns:out.append('<th>'+esc(sm[k].label)+'</th>')
    out.append('</tr></thead><tbody>')
    ids=set()
    for card in page.rows:
        need(card.deal_id not in ids);ids.add(card.deal_id);fields=validate_card(card,sm)
        link=PATH+"?"+urlencode({"deal_id":card.deal_id})
        out.append('<tr><td data-label="Закупка"><a href="'+esc(link)+'"><strong>'+esc(card.title)+'</strong></a><div class="meta">'+esc(card.buyer)+'</div></td>')
        for k in q.columns:
            s=sm[k];values=[f for (fid,_),f in fields.items() if fid==k]
            rendered=[cell(s,f.effective,f.coverage,f.provenance) for f in values] or [cell(s,Observation("UNKNOWN"))]
            out.append('<td data-label="'+esc(s.label)+'"><div>'+'</div><div>'.join(rendered)+'</div></td>')
        out.append('</tr>')
    out.append('</tbody></table></div>')
    if not page.rows:out.append('<p class="card">Нет карточек, соответствующих выбранным условиям. Это не означает отсутствие закупок на рынке.</p>')
    if q.after_deal_id:out.append('<a href="'+esc(query_url(q))+'">← К первой странице</a> ')
    if page.next_after_deal_id:out.append('<a href="'+esc(query_url(q,page.next_after_deal_id))+'">Следующая →</a>')
    return ''.join(out)+'</main></body></html>'

def hidden(fields):
    return ''.join('<input type="hidden" name="'+esc(k)+'" value="'+esc(v)+'">' for k,v in fields.items())

def editable_value(s,o):
    raw=form_value(o.value,s) if o.state=="KNOWN" else ""
    if s.kind=="ENUM":return select("value","Значение",{"":"— Пусто —",**dict(s.options)},raw)
    if s.kind=="BOOLEAN":return select("value","Значение",{"":"— Пусто —","true":"Да","false":"Нет"},raw)
    return input_field("value","Значение"+(" ("+s.unit+")" if s.unit else ""),raw, "date" if s.kind=="DATE" else "text")

def observation_detail(s,o,label):
    if not o:return '<p class="meta">'+esc(label)+': не передано</p>'
    out=['<div><strong>'+esc(label)+': </strong>'+cell(s,o,technical=True)]
    if o.source_revision:out.append('<p class="meta">Версия источника: '+esc(o.source_revision)+'</p>')
    if o.reason:out.append('<p class="meta">Основание: '+esc(o.reason)+'</p>')
    if o.evidence:
        out.append('<details><summary>Основания ('+str(len(o.evidence))+')</summary><ul>')
        for e in o.evidence[:32]:
            out.append('<li>'+esc({"SOURCE_DOCUMENT":"Документ","SOURCE_RECORD":"Запись источника","OWNER_ATTESTATION":"Отметка владельца","DERIVATION":"Основание вывода"}.get(e.kind,e.label))+((' · '+esc(e.observed_at_utc)) if e.observed_at_utc else '')+((' · '+esc(e.reference)) if e.reference else '')+'</li>')
        out.append('</ul>')
        if len(o.evidence)>32:out.append('<p class="meta">Показаны первые 32 из '+str(len(o.evidence))+' оснований; полный набор сохраняется в источнике.</p>')
        out.append('</details>')
    return ''.join(out)+'</div>'

def field_detail(s,f,card,secret,now,*,mutation_policy=None,protected=False,append_enabled=False,placeholder=False):
    o=f.effective if f else Observation("UNKNOWN");item=f.item_id if f else None
    out=['<div class="field"><div><strong>'+esc(s.label)+'</strong>']
    if item:out.append('<div class="meta">Позиция '+esc(item)+'</div>')
    if placeholder:
        out.append('</div><div><span class="tag tag-unknown">Не заполнено</span><div class="meta">Дополнительное поле для заполнения; в итогах анализа не учитывается.</div>')
    else:
        out.append('</div><div>'+cell(s,o,f.coverage if f else None,f.provenance if f else None))
    if f and (f.extracted or f.owner_override or f.effective.state!="UNKNOWN" or validate_coverage(f.coverage).state!="UNRECORDED" or f.provenance is not None):
        out.append('<details><summary>Документы и основания'+(' ('+str(len(o.evidence))+')' if o.evidence else '')+' · ручное значение</summary>')
        if not f.extracted:out.append(observation_detail(s,None,"Из документов"))
        for assertion in f.extracted:out.append(observation_detail(s,assertion,"Источник / утверждение"))
        out.append(observation_detail(s,f.owner_override,"Ручная запись"))
        out.append('</details>')
        out.append(coverage_detail(f.coverage,f.provenance,f.effective))
    if s.field_id in ("decision.owner_place","economics.competitor_winner_price"):
        from tools.company_mc_owner_result_evidence import result_evidence_html
        if f and f.canonical_evidence_state=="OWNER_ATTESTED_NOT_VERIFIED":
            out.append(result_evidence_html(f.canonical_evidence,competitor=s.field_id=="economics.competitor_winner_price"))
        else:out.append('<p class="meta">Точная отметка владельца не установлена или не подтверждена.</p>')
    if editable(s) and not card.archived and (item is not None or not s.repeatable):
        out.append('<details><summary>Редактировать значение</summary><p class="meta">Это меняет только анализ, не решение об участии, заявку или договор.</p><form method="post" action="'+PATH+'">')
        if mutation_policy is not None:
            from tools.company_mc_owner_mutation_policy import field_hint
            out.append('<p class="meta">'+esc(field_hint(currently_missing=o.state=="UNKNOWN" and (not f or not f.owner_override)))+'</p>')
        out.append(hidden(issue(secret,"SET_OVERRIDE",card,s,item,now,protected=protected)))
        edit_state=o.state if o.state!="CONFLICT" else "UNKNOWN"
        out.append(select("state","Статус",{k:v for k,v in STATES.items() if k!="CONFLICT"},edit_state)+editable_value(s,o)+area("reason","Основание ручной правки"))
        out.append('<button>Сохранить ручное значение</button></form>')
        if f and f.owner_override:
            out.append('<form method="post" action="'+PATH+'">'+hidden(issue(secret,"CLEAR_OVERRIDE",card,s,item,now,protected=protected))+area("reason","Причина снятия ручного значения")+'<button>Вернуть значение из источника</button></form>')
        out.append('</details>')
        if append_enabled and protected and o.state=="UNKNOWN" and (f is None or f.owner_override is None):
            out.append('<details><summary>Добавить отсутствующее значение</summary><p class="meta">Реестр проверит историю; ранее существовавшее значение требует защищённой замены.</p><form method="post" action="'+PATH+'">'+
                hidden(issue(secret,"ADD_MISSING_OVERRIDE",card,s,item,now,protected=True))+
                select("state","Статус",{"KNOWN":STATES["KNOWN"],"NOT_APPLICABLE":STATES["NOT_APPLICABLE"]},"KNOWN")+
                editable_value(s,Observation("UNKNOWN"))+area("reason","Основание нового значения")+'<button>Дополнить</button></form></details>')
    elif not editable(s):
        label=("Расчёт / рекомендация AI, не факт подачи или цена заявки." if s.field_id in PHASE2_AI_FIELDS
            else "Ручная отметка владельца, независимо не проверена; изменение в исходной карточке." if s.field_id in ("decision.owner_place","economics.competitor_winner_price")
            else "Факт из реестра владельца; изменение только в исходной карточке." if s.field_id in PHASE2_CANONICAL_FIELDS
            else "Показано из исходной карточки; изменение вне анализа.")
        out.append('<p class="meta">'+esc(label)+'</p>')
    return ''.join(out)+'</div></div>'

def _card_groups(sm,fields):
    groups={}
    for sp in sm.values():groups.setdefault(sp.group,[]).append(sp)
    for group,ss in groups.items():
        repeated=any(sp.repeatable for sp in ss)
        if repeated:
            need(all(sp.repeatable for sp in ss))
            keys={sp.field_id for sp in ss}
            items=sorted({item for fid,item in fields if fid in keys and item})
            rows=[(item,[(sp,fields.get((sp.field_id,item),FieldValue(sp.field_id,item,(),None,Observation("UNKNOWN")))) for sp in ss]) for item in items]
        else:
            rows=[(None,[(sp,fields.get((sp.field_id,None),FieldValue(sp.field_id,None,(),None,Observation("UNKNOWN")))) for sp in ss])]
        yield group,ss,repeated,rows

def _visible(field,view):
    if view=="all":return True
    if view in STATES:return field.effective.state==view
    return field.effective.state=="UNKNOWN" and validate_coverage(field.coverage).state==view

def _executive_summary(sm,fields):
    # Only existing typed scalar values and exact real risk occurrences; no
    # economic computation, legal current-state check, or owner decision inference.
    def get(fid,item=None):
        f=fields.get((fid,item));return f.effective if f else Observation("UNKNOWN")
    def value(fid,item=None):
        return display(sm[fid],get(fid,item)) if fid in sm else "Не установлено"
    def row(fid,label=None,unknown=None):
        if fid not in sm:return ""
        o=get(fid);v=unknown if unknown is not None and o.state=="UNKNOWN" else value(fid)
        f=fields.get((fid,None))
        c=validate_coverage(f.coverage if f else None);p=validate_provenance(f.provenance if f else None,c,o)
        note=""
        if o.state=="UNKNOWN":
            # The executive view must not hide the same review distinction
            # that the detailed card already preserves. A missing optional
            # row is not evidence of an attempted search.
            if f is None:
                v=unknown or "Не заполнено"
                note="Проверка не зафиксирована"
            elif unknown is None:
                v=COVERAGE_LABELS[c.state]
            else:
                note=COVERAGE_LABELS[c.state]
        elif o.state in ("KNOWN","NOT_APPLICABLE"):
            note=_provenance_caption(sm[fid],o,c,p)
            if o.state=="KNOWN" and o.verification=="VERIFIED" and not o.review_required:
                note+=" · сверено"
        return '<div><dt>'+esc(label or sm[fid].label)+'</dt><dd>'+esc(v)+('<small> · '+esc(note)+'</small>' if note else '')+'</dd></div>'
    def group(title,rows):
        rows=''.join(rows);return '<h3>'+esc(title)+'</h3><dl class="summary-grid">'+rows+'</dl>' if rows else ""
    out=['<section class="card"><h2>Кратко о закупке</h2><p class="muted">Сводка по сохранённым сведениям. Источник и независимая сверка — разные вещи: отметка «сверено» означает подтверждённую независимую проверку; без неё такая проверка не подтверждена. Сроки по источнику не подтверждают действующий юридический статус.</p>']
    out.append(group("Решение и сроки",[
      row("decision.owner_decision","Решение владельца"),row("decision.submitted","Подача отмечена"),row("decision.ai_recommendation","Рекомендация (не решение владельца)","Не зафиксирована"),
      row("decision.profile_match","Соответствие профилю"),row("procedure.deadline_at","Срок по источнику")]))
    out.append(group("Экономика",[
      row("economics.nmc","Начальная цена"),row("economics.offer","Цена нашего предложения"),row("economics.recommended_offer","Рекомендуемая цена (расчёт)","Расчёт не зафиксирован"),
      row("economics.direct_cost","Прямые расходы","Расчёт не зафиксирован"),row("economics.profit_estimate","Прибыль / остаток (расчёт)","Расчёт не зафиксирован")]))
    out.append(group("Ключевые условия",[
      row("scope.service_kind","Предмет"),row("delivery.mode","Формат работы"),row("scope.cms","CMS"),row("scope.period_end","Окончание работ"),
      row("economics.payment_days","Оплата, срок"),row("economics.payment_time_basis","Календарь оплаты"),row("economics.advance","Аванс"),
      row("economics.application_security","Обеспечение заявки"),row("economics.performance_security","Обеспечение договора"),
      row("backup.required","Резервное копирование")]))
    if "risk_item.description" in sm or "decision.risk_level" in sm:
        out.append('<h3>Риски и следующий шаг</h3><dl class="summary-grid">'+row("decision.risk_level","Общий уровень риска")+row("decision.next_action","Рекомендуемый шаг","Не зафиксирован")+'</dl>')
        risk_ids=sorted(item for (fid,item),f in fields.items() if fid=="risk_item.description" and item and f.effective.state=="KNOWN")
        if risk_ids:
            out.append('<p>Зафиксировано описаний рисков: '+str(len(risk_ids))+'</p><ul>')
            rank={"CRITICAL":4,"HIGH":3,"MEDIUM":2,"LOW":1}
            risk_ids.sort(key=lambda item:(-rank.get(get("risk_item.level",item).value,0),item))
            for item in risk_ids[:3]:
                level=get("risk_item.level",item)
                out.append('<li>'+esc(value("risk_item.description",item))+(' · '+esc(value("risk_item.level",item)) if level.state=="KNOWN" else '')+'</li>')
            out.append('</ul>')
            if len(risk_ids)>3:out.append('<p class="muted">Остальные описания — в разделе рисков ниже.</p>')
        else:out.append('<p class="muted">Описание рисков не зафиксировано. Это не означает отсутствие рисков.</p>')
    return ''.join(out)+'</section>'

def _card_summary(card,groups,view):
    displayed=[f for _,_,_,rows in groups for _,pairs in rows for _,f in pairs]
    all_fields=list(card.fields)
    optional=len(displayed)-len(all_fields);need(optional>=0)
    values=Counter(f.effective.state for f in all_fields)
    unknown=Counter(validate_coverage(f.coverage).state for f in all_fields if f.effective.state=="UNKNOWN")
    known=[f for f in all_fields if f.effective.state=="KNOWN"]
    provenance=Counter(validate_provenance(f.provenance,f.coverage,f.effective).state for f in known)
    sourced=sum(bool(f.effective.evidence or validate_coverage(f.coverage).evidence) for f in known)
    unclassified=sum(provenance[k] for k in ("UNRECORDED","SOURCE_LINKED_UNCLASSIFIED","SOURCE_UNCLEAR"))
    out=['<section class="card analysis-summary"><h2>Что известно</h2><p><strong>Учтено полей анализа: '+str(len(all_fields))+'</strong> · повторяемые строки считаются отдельно.</p><p>Дополнительные пустые поля для заполнения: '+str(optional)+' (не входят в итоги).</p><p>Известно: '+str(values["KNOWN"])+', со ссылками: '+str(sourced)+'. Указано в документации: '+str(provenance["DIRECT_DOCUMENT_STATEMENT"])+', расчёты и выводы: '+str(provenance["ANALYTIC_DERIVATION"])+', подтверждено владельцем: '+str(provenance["OWNER_ATTESTED"])+', происхождение не уточнено: '+str(unclassified)+'. Не установлено: '+str(values["UNKNOWN"])+'. Не применяется: '+str(values["NOT_APPLICABLE"])+'. Противоречия: '+str(values["CONFLICT"])+'.</p><p class="muted">Ссылка на документ не устанавливает, является ли значение прямым утверждением или выводом. Независимая проверка отражается отдельно. Отсутствие сведений в проверенном комплекте не означает отсутствие обязательства во всех документах или действующих условиях закупки.</p><h3>Проверка недостающих сведений</h3><ul>']
    for state,label in COVERAGE_LABELS.items():
        if state=="REVIEWED_FOUND":continue
        out.append('<li>'+esc(label)+': '+str(unknown[state])+'</li>')
    out.append('</ul><h3>Показать</h3><nav aria-label="Фильтр карточки">')
    for key,label in CARD_VIEWS.items():
        n=len(all_fields) if key=="all" else values[key] if key in STATES else unknown[key]
        link=PATH+"?"+urlencode({"deal_id":card.deal_id,"view":key})
        out.append('<a href="'+esc(link)+'"'+(' aria-current="true"' if key==view else '')+'>'+esc(label)+' ('+str(n)+')</a>')
    return ''.join(out)+'</nav></section>'

def render_card(card,specs,secret,now,*,synthetic=False,mutation_policy=None,protected=False,append_enabled=False,view="all"):
    sm=specs_map(specs);fields=validate_card(card,sm);need(view in CARD_VIEWS)
    groups=list(_card_groups(sm,fields))
    out=[html_start("Карточка анализа"),'<p><a href="'+PATH+'">← Все карточки и фильтры</a> · <a href="/registry#tender-'+esc(card.deal_id)+'">Карточка в реестре</a></p><div class="card"><h2>'+esc(card.title)+'</h2><p>'+esc(card.buyer)+'</p><p class="meta">Версия анализа: '+str(card.analysis_revision)+' · отдельно от статуса закупки.</p></div>']
    if card.catalog_version is not None:
        need(card.catalog_version in CATALOG_RELEASES and CATALOG_RELEASES[card.catalog_version][0]==len(specs))
        out.append('<p class="meta">Каталог '+esc(card.catalog_version)+' · '+str(len(specs))+' полей</p>')
    if mutation_policy is not None:
        from tools.company_mc_owner_mutation_policy import render_policy
        out.append(render_policy(mutation_policy,scope=(("analysis",card.deal_id,card.analysis_revision),)))
    if synthetic or card.synthetic:out.append('<p class="error">ДЕМОНСТРАЦИЯ · синтетическая карточка.</p>')
    if card.archived:out.append('<p class="card">Архивная закупка. Для правки анализа восстановите её в реестре.</p>')
    out.append(_executive_summary(sm,fields));out.append(_card_summary(card,groups,view));out.append('<div class="groups">')
    shown=0
    for group,ss,repeated,rows in groups:
        all_group=[f for _,pairs in rows for _,f in pairs if (f.field_id,f.item_id) in fields]
        count=Counter(f.effective.state for f in all_group)
        placeholders=sum((f.field_id,f.item_id) not in fields for _,pairs in rows for _,f in pairs)
        visible=[(item,[(sp,f) for sp,f in pairs if view=="all" or (f.field_id,f.item_id) in fields and _visible(f,view)]) for item,pairs in rows]
        if view!="all" and not any(pairs for _,pairs in visible):continue
        out.append('<details class="card"'+(' open' if view!="all" else '')+'><summary>'+esc(group)+' · известно '+str(count["KNOWN"])+' / не установлено '+str(count["UNKNOWN"])+(' / прочие '+str(count["NOT_APPLICABLE"]+count["CONFLICT"]) if count["NOT_APPLICABLE"]+count["CONFLICT"] else '')+(' · доп. пустых '+str(placeholders) if placeholders else '')+'</summary>')
        if repeated:
            if ss[0].field_id.startswith("clarification_item."):
                out.append('<p class="meta">Статусы вопросов — только отметки владельца; ничего не отправляется автоматически.</p>')
            if ss[0].field_id.startswith("risk_item."):
                out.append('<p class="meta">Риски не меняют решение об участии и не запускают действия.</p>')
            if not rows:out.append('<p class="muted">Позиции не установлены. Это не означает их отсутствие в документации.</p>')
        for i,(item,pairs) in enumerate(visible,1):
            if not pairs:continue
            if repeated:out.append('<h3>Позиция '+str(i)+'</h3>')
            for sp,f in pairs:
                shown+=1;out.append(field_detail(sp,f,card,secret,now,mutation_policy=mutation_policy,protected=protected,append_enabled=append_enabled,placeholder=(f.field_id,f.item_id) not in fields))
        first=next((sp for sp in ss if editable(sp)),None)
        if repeated and first and not card.archived and view=="all":
            item='manual:'+str(uuid.uuid4())
            out.append('<details><summary>Добавить позицию</summary><p class="meta">Заполните первое поле и сохраните. Остальные поля той же позиции станут доступны после сохранения.</p><form method="post" action="'+PATH+'">'+hidden(issue(secret,"ADD_MISSING_OVERRIDE" if protected and append_enabled else "SET_OVERRIDE",card,first,item,now,protected=protected))+hidden({"state":"KNOWN"})+editable_value(first,Observation("UNKNOWN"))+area("reason","Основание новой позиции")+'<button>Добавить позицию</button></form></details>')
        out.append('</details>')
    if not shown and view!="all":out.append('<p class="card">Нет строк с выбранным статусом в этой карточке.</p>')
    return ''.join(out)+'</div></main></body></html>'
