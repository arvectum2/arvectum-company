"""Optional owner-only review of an exact pending tender operation. No default transport."""
from dataclasses import dataclass
from datetime import datetime,timezone
from typing import Protocol
from urllib.parse import parse_qsl
import hashlib,hmac,html,json,re,secrets

PATH="/tender-approvals"
MAX_BODY=8192
OPERATIONS={
    "tender_create":"Добавление закупки","tender_update":"Изменение закупки",
    "tender_analysis_update":"Изменение анализа","tender_analysis_prefill":"Заполнение анализа из подготовленного источника",
    "tender_archive":"Архивирование закупки","tender_restore":"Восстановление закупки",
}
HEX=re.compile(r"[a-f0-9]{64}")
TICKET=re.compile(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]{43}")
NONCE=re.compile(r"[a-f0-9]{32}")
DENY={"authorization","authContext","organization_id","owner_id","owner_actor_id","actor_id","principal",
      "credential","credentials","password","access_token","refresh_token","api_key","__proto__","prototype","constructor"}

class ApprovalFormError(ValueError):pass
class ApprovalUnavailable(RuntimeError):pass

def need(ok):
    if not ok:raise ApprovalFormError("Запрос подтверждения не соответствует точному ожидаемому действию.")
def esc(v):return html.escape(str(v),quote=True)
def digest(v):return hashlib.sha256(v.encode("utf-8")).hexdigest()
def now_ms(now):
    need(type(now) is datetime and now.utcoffset() is not None)
    return int(now.timestamp()*1000)

@dataclass(frozen=True)
class OwnerReviewBinding:
    owner_identity_sha256:str
    actor_id:str
    def __post_init__(self):
        need(type(self.owner_identity_sha256) is str and HEX.fullmatch(self.owner_identity_sha256)
             and self.actor_id=="amc-owner:"+self.owner_identity_sha256[:24])

@dataclass(frozen=True)
class OwnerReviewContext:
    """Created only after owner HTTP auth (and POST CSRF). Not a credential.
    A local transport must separately authenticate the sender and exact action.
    """
    binding:OwnerReviewBinding
    action:str
    approval_id:str
    verified_at_ms:int
    nonce:str
    record_sha256:str|None=None
    review_ticket_sha256:str|None=None
    decision:str|None=None

class TenderApprovalPort(Protocol):
    binding:OwnerReviewBinding
    def review(self,approval_id:str,owner_context:OwnerReviewContext)->dict:...
    def approve(self,approval_id:str,review_ticket:str,decision:str,owner_context:OwnerReviewContext)->dict:...

def _pairs(raw,limit,maxfields):
    need(type(raw) is str and len(raw.encode("utf-8"))<=limit and not re.search(r"%(?![0-9A-Fa-f]{2})",raw))
    try:pairs=parse_qsl(raw,keep_blank_values=True,strict_parsing=True,encoding="utf-8",errors="strict",max_num_fields=maxfields) if raw else []
    except (ValueError,UnicodeError):raise ApprovalFormError("Некорректная форма.") from None
    result=dict(pairs);need(len(result)==len(pairs));return result

def parse_review_query(raw):
    f=_pairs(raw,256,1)
    if not f:return None
    need(set(f)=={"id"} and HEX.fullmatch(f["id"]));return f["id"]

def _safe_arg(v,depth=0):
    need(depth<=32)
    if v is None or type(v) is bool:return
    if type(v) is int:need(abs(v)<=2**53-1);return
    if type(v) is str:need(len(v.encode("utf-8"))<=65536 and "\x00" not in v);return
    if type(v) is list:
        need(len(v)<=1024)
        for x in v:_safe_arg(x,depth+1)
        return
    need(type(v) is dict and len(v)<=256)
    for k,x in v.items():
        need(type(k) is str and k not in DENY);_safe_arg(x,depth+1)

def validate_review(v,approval_id,now):
    need(type(v) is dict and set(v)=={"state","approval_id","operation","exact_arguments","expires_at","record_sha256","review_ticket"})
    need(v["state"]=="OWNER_REVIEW_REQUIRED" and v["approval_id"]==approval_id and HEX.fullmatch(approval_id)
         and v["operation"] in OPERATIONS and type(v["record_sha256"]) is str and HEX.fullmatch(v["record_sha256"])
         and type(v["review_ticket"]) is str and len(v["review_ticket"])<=1024 and TICKET.fullmatch(v["review_ticket"])
         and type(v["expires_at"]) is int and 0<v["expires_at"]-now_ms(now)<=302000)
    args=v["exact_arguments"];need(type(args) is dict);_safe_arg(args)
    need(len(json.dumps(args,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode("utf-8"))<=32768)
    return v

def verified_context(binding,action,approval_id,now,*,record_sha256=None,review_ticket=None):
    need(type(binding) is OwnerReviewBinding and action in ("VIEW","APPROVE") and HEX.fullmatch(approval_id))
    if action=="APPROVE":
        need(type(record_sha256) is str and HEX.fullmatch(record_sha256) and type(review_ticket) is str and TICKET.fullmatch(review_ticket))
    else:need(record_sha256 is None and review_ticket is None)
    return OwnerReviewContext(binding,action,approval_id,now_ms(now),secrets.token_hex(16),record_sha256,
        digest(review_ticket) if review_ticket is not None else None,"APPROVE" if action=="APPROVE" else None)

def _signature(secret,binding,v):
    payload=[binding.owner_identity_sha256,v["id"],v["operation"],v["record_sha256"],v["expires_at"],digest(v["review_ticket"]),v["nonce"],"APPROVE"]
    return hmac.new(secret,json.dumps(payload,separators=(",",":"),ensure_ascii=True).encode(),hashlib.sha256).hexdigest()

def issue(secret,binding,review,now):
    v=validate_review(review,review["approval_id"],now)
    f={"id":v["approval_id"],"operation":v["operation"],"record_sha256":v["record_sha256"],"expires_at":str(v["expires_at"]),
       "review_ticket":v["review_ticket"],"nonce":secrets.token_hex(16)}
    return f|{"csrf":_signature(secret,binding,f)}

def parse_approval_form(raw,secret,binding,now):
    need(type(raw) is bytes and 0<len(raw)<=MAX_BODY)
    try:f=_pairs(raw.decode("utf-8"),MAX_BODY,8)
    except UnicodeError:raise ApprovalFormError("Некорректная форма.") from None
    need(set(f)=={"id","operation","record_sha256","expires_at","review_ticket","nonce","csrf","decision"}
        and HEX.fullmatch(f["id"]) and f["operation"] in OPERATIONS and HEX.fullmatch(f["record_sha256"])
        and re.fullmatch(r"[0-9]{1,16}",f["expires_at"]) and len(f["review_ticket"])<=1024 and TICKET.fullmatch(f["review_ticket"])
        and NONCE.fullmatch(f["nonce"]) and HEX.fullmatch(f["csrf"]) and f["decision"]=="APPROVE")
    need(0<int(f["expires_at"])-now_ms(now)<=302000 and hmac.compare_digest(f["csrf"],_signature(secret,binding,f)))
    return f

def validate_approved(v,f):
    need(type(v) is dict and set(v)=={"state","approval_id","operation","expires_at","record_sha256","executed"}
         and v["state"]=="APPROVED_ONCE_RETRY_EXACT_TOOL" and v["approval_id"]==f["id"] and v["operation"]==f["operation"]
         and v["record_sha256"]==f["record_sha256"] and type(v["expires_at"]) is int and v["expires_at"]==int(f["expires_at"])
         and v["executed"] is False)
    return v

def _page(title,body):
    return ('<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'+
     '<title>'+esc(title)+'</title><style>body{font:16px system-ui,sans-serif;margin:0;background:#f3f5f9;color:#172132}main{max-width:900px;margin:auto;padding:1rem}section{background:white;padding:1rem;border:1px solid #ccd5df;border-radius:10px;margin:.8rem 0}a{color:#125c9d}label,input,button{display:block;max-width:100%;box-sizing:border-box;font:inherit}input{width:100%;margin:.5rem 0;padding:.6rem}button{padding:.7rem;border:1px solid #075da9;background:#075da9;color:white;border-radius:6px}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#eef2f6;padding:.8rem}code{overflow-wrap:anywhere}</style>'+
     '<main><nav><a href="/registry">← Реестр закупок</a> · <a href="/">AMC</a></nav><h1>'+esc(title)+'</h1>'+body+'</main></html>')

def render_lookup():
    return _page("Подтверждение операции с закупкой",
        '<p>Введите точный ID ожидающего подтверждения. Общего списка операций нет.</p><section><form method="get" action="'+PATH+'">'+
        '<label>Точный ID<input name="id" type="text" minlength="64" maxlength="64" pattern="[a-f0-9]{64}" required></label><button>Посмотреть операцию</button></form></section>')

def render_review(review,secret,binding,now):
    f=issue(secret,binding,review,now)
    exact=json.dumps(review["exact_arguments"],ensure_ascii=False,indent=2,allow_nan=False)
    hidden=''.join('<input type="hidden" name="'+esc(k)+'" value="'+esc(v)+'">' for k,v in f.items())
    expires=datetime.fromtimestamp(review["expires_at"]/1000,timezone.utc).isoformat()
    return _page("Проверьте точную операцию",
        '<section><h2>'+esc(OPERATIONS[review["operation"]])+'</h2><p>Операция: <code>'+esc(review["operation"])+
        '</code></p><p>ID: <code>'+esc(review["approval_id"])+'</code></p><p>Действует до '+esc(expires)+
        ' UTC. SHA-256 записи: <code>'+esc(review["record_sha256"])+'</code></p><h3>Точные аргументы</h3><pre>'+esc(exact)+
        '</pre></section><section><p>Подтверждение разрешает только один повтор этого точного исходного запроса. Закупка сейчас не меняется, заявка никуда не отправляется.</p>'+
        '<form method="post" action="'+PATH+'">'+hidden+'<button name="decision" value="APPROVE">Подтвердить точную операцию один раз</button></form>'+
        '<p><a href="/registry">Не подтверждать, вернуться к реестру</a></p></section>')

def render_approved(v):
    return _page("Операция подтверждена однократно",
        '<p>Разрешён один повтор исходного запроса <code>'+esc(v["operation"])+'</code>.</p><p>ID: <code>'+esc(v["approval_id"])+
        '</code></p><p>Действие с закупкой ещё не выполнено. Вернитесь в исходный чат и повторите точный запрос; здесь нет запуска операции.</p>')
