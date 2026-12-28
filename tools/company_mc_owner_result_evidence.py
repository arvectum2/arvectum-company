"""Phase2 owner-attested result provenance. Never fetch or verify the source."""
from datetime import date,datetime,timezone
from urllib.parse import urlsplit,unquote,parse_qsl
from unicodedata import category
import html,re

PLACEMENT_STAGES={"PUBLISHED_RANKING":"Опубликованный рейтинг","FINAL_PROTOCOL":"Итоговый протокол"}
COMPETITOR_STAGES={"FINAL_PROTOCOL":"Итоговый протокол","PUBLISHED_WINNER_RESULT":"Опубликованный результат победителя"}
STAGES=PLACEMENT_STAGES|COMPETITOR_STAGES
FIELDS={"stage","reference","reported_source_revision","result_at_utc","result_date"}
def require(ok):
    if not ok:raise ValueError("Отметка результата требует точного основания владельца.")

def stable_https(raw):
    try:
        p=urlsplit(raw);d=unquote(raw,errors="strict")
        require(p.scheme=="https" and p.hostname and not p.username and not p.password and p.port in (None,443)
                and not p.fragment and "%" not in d and not re.search(r"%(?![0-9a-fA-F]{2})",raw)
                and not any(c.isspace() or c==chr(92) or category(c).startswith("C") for c in d))
        for k,_ in parse_qsl(p.query,keep_blank_values=True):
            require(not re.search(r"token|auth|signature|session|credential|secret|password|api.?key|access|^sig$|^key$",k,re.I))
        return raw
    except (ValueError,UnicodeError):return None

def clean(raw,n,required=False):
    require(type(raw) is str and len(raw)<=n and not any(category(c).startswith("C") for c in raw))
    value=raw.strip();require(not required or bool(value))
    if "://" in value:require(stable_https(value) is not None)
    return value or None

def evidence(stage,reference,revision,result_date,result_at_utc,*,competitor=False):
    require(stage in (COMPETITOR_STAGES if competitor else PLACEMENT_STAGES))
    reference=clean(reference,512,True);revision=clean(revision,128)
    require(not(result_date and result_at_utc))
    day=None;instant=None
    if result_date:
        require(type(result_date) is str and re.fullmatch(r"\d{4}-\d\d-\d\d",result_date))
        day=date.fromisoformat(result_date).isoformat()
    if result_at_utc:
        require(type(result_at_utc) is str and len(result_at_utc)<=80)
        v=datetime.fromisoformat(result_at_utc);require(v.utcoffset() is not None and not result_at_utc.endswith("-00:00"))
        instant=v.astimezone(timezone.utc).isoformat()
    return {"stage":stage,"reference":reference,"reported_source_revision":revision,"result_at_utc":instant,"result_date":day}

def normalize(raw,*,competitor=False):
    require(type(raw) is dict and {"stage","reference"}<=set(raw)<=FIELDS)
    require(all(raw.get(k) is None or type(raw[k]) is str for k in ("reported_source_revision","result_date","result_at_utc")))
    return evidence(raw["stage"],raw["reference"],raw.get("reported_source_revision") or "",
        raw.get("result_date") or "",raw.get("result_at_utc") or "",competitor=competitor)

def result_evidence_html(raw,*,competitor=False):
    esc=lambda x:html.escape(str(x),quote=True)
    try:v=normalize(raw,competitor=competitor)
    except (ValueError,TypeError,KeyError,OverflowError):return '<p class="muted">Основание владельца не установлено.</p>'
    ref=v["reference"];url=stable_https(ref)
    ref_html='<a href="'+esc(url)+'" rel="noopener noreferrer">'+esc(ref)+'</a>' if url else esc(ref)
    out='<p class="meta">Со слов владельца, независимо не проверено: '+esc(STAGES[v["stage"]])+' · '+ref_html
    if v["reported_source_revision"]:out+=' · версия '+esc(v["reported_source_revision"])
    if v["result_date"]:out+=' · дата '+esc(v["result_date"])+' (время не указано)'
    if v["result_at_utc"]:out+=' · время '+esc(v["result_at_utc"])
    return out+'</p>'
