"""Unwired AMC exact-batch review page candidate.

No live handler/endpoint, owner identity provider, native/DB call, or nonce
ledger. The future server must authenticate actual owner identity before
using this module, keep its secret and immutable manifest private, enforce
durable nonce claim after a matching POST, and use only the existing native
per-ID gate. Rendering and validation never grant or execute anything.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import hmac
import html
import json
import re
import secrets

from tools import company_mc_owner_tender_approvals as native
from tools import company_mc_owner_tender_batch_review as batch

PATH = "/tender-approvals/batch"  # candidate only, not registered
DECISION = "APPROVE_EXACT_BATCH"
MAX_FORM_BYTES = 8192
HOST = re.compile(r"[A-Za-z0-9.-]{1,253}(?::[0-9]{1,5})?")
FORM_KEYS = {"batch_sha256", "page_sha256", "expires_at", "selected_ids", "nonce", "csrf", "decision"}
LABEL = {
    "UNDECIDED": "Решение не зафиксировано", "GO": "Участвовать",
    "PENDING": "Результат ожидается", "WON": "Победа", "SIGNED": "Подписан", "EXECUTION": "Исполняется",
}
RECEIPT = {
    "NATIVE_APPROVAL_RECEIPT_CONFIRMED": "Разрешение ARC подтверждено",
    "UNCERTAIN_NATIVE_RESULT_RECONCILE": "Ответ не подтверждён; требуется сверка",
    "HOLD_AFTER_UNCERTAIN_PREDECESSOR": "Остановлено до сверки предыдущего",
    "NOT_ATTEMPTED": "Не запрашивалось",
    "NOT_DISPATCHED_BATCH_EXPIRED": "Не запрашивалось: срок пакета истёк до вызова ARC",
}


def need(ok):
    batch.need(ok)


def esc(value):
    return html.escape(str(value), quote=True)


def when(ms):
    return datetime.fromtimestamp(ms/1000, timezone.utc).strftime("%d.%m.%Y %H:%M:%S UTC")


def _money(value):
    need(value is None or type(value) is int and 1 <= value <= 10**15)
    return value


def rubles(value):
    if value is None:
        return "Не указана"
    whole, cents = divmod(value, 100)
    return f"{whole:,}".replace(",", " ") + (f",{cents:02d}" if cents else "") + " ₽"


def _procedure(row):
    values = {x for x in (row.get("reported_procedure_id"), row["identity"].get("native_id")) if x is not None}
    need(len(values) == 1)
    number = next(iter(values))
    need(batch.bounded_text(number, 128))
    return number


@dataclass(frozen=True, slots=True)
class ReviewPage:
    raw: bytes
    digest: str

    def checked(self):
        need(type(self.raw) is bytes and len(self.raw) <= 262144)
        need(type(self.digest) is str and native.HEX.fullmatch(self.digest) and batch.sha(self.raw) == self.digest)
        v = json.loads(self.raw)
        need(type(v) is dict and batch.encode(v) == self.raw)
        return v


def build_review_page(manifest, binding, held_batch_digest, current_rows, now, *, won_scope=None):
    """Pin exact human labels and complete current row digest before display."""
    v = batch._validated(manifest, binding, held_batch_digest, now, won_scope=won_scope)
    batch._current_preimage_check(v, current_rows, won_scope=won_scope)
    public = batch.project_owner_page(manifest, binding, held_batch_digest, now, won_scope=won_scope)
    rows = []
    for item, row in zip(public["rows"], current_rows, strict=True):
        need(batch.bounded_text(row.get("title"), 2048) and batch.bounded_text(row.get("customer_name"), 2048))
        need(row.get("law") in ("44", "223", "OTHER", "UNKNOWN"))
        need("offer_kopecks" in row and "reported_contract_state" in row
             and row["reported_contract_state"] in (None, "SIGNED", "EXECUTION"))
        labels = {"title": row["title"], "customer_name": row["customer_name"],
                  "procedure_id": _procedure(row), "law": row["law"]}
        # Only the already-held historical submission flag changes.
        won=item["action"]=="RECORD_OUTCOME"
        facts = {"submitted": row["submitted"], "offer_kopecks": _money(row["offer_kopecks"]),
                 "submission_date": None, "owner_decision": row["owner_decision"],
                 "owner_outcome": row["owner_outcome"], "reported_contract_state": row["reported_contract_state"],
                 "award_kopecks":_money(row.get("award_kopecks")),
                 "reported_contract_kopecks":_money(row.get("reported_contract_kopecks"))}
        rows.append({
            **item, **labels, "current_row_sha256": batch.sha(batch.encode(row)),
            "current": facts, "proposed": {**facts, **({"owner_outcome":"WON"} if won else {"submitted":True})},
        })
    is_won=v["schema"]=="amc.tender-won-batch-review/1"
    data = {"schema": "amc.tender-won-batch-page/1" if is_won else "amc.tender-batch-page/1", "batch_sha256": held_batch_digest,
            "actor_id": binding.actor_id, "owner_identity_sha256": binding.owner_identity_sha256,
            "expires_at": public["expires_at"], "ordered_ids": list(v["ordered_ids"]),
            "rows": rows}
    if is_won:data["won_source_packet_sha256"]=v["won_source_packet_sha256"]
    raw = batch.encode(data)
    return ReviewPage(raw, batch.sha(raw))


def _page(page, binding, held_page_digest, now, *, won_scope=None):
    need(type(page) is ReviewPage and type(binding) is native.OwnerReviewBinding)
    need(type(held_page_digest) is str and native.HEX.fullmatch(held_page_digest)
         and page.digest == held_page_digest)
    v = page.checked()
    keys={"schema","batch_sha256","actor_id","owner_identity_sha256","expires_at","ordered_ids","rows"}
    won=v.get("schema")=="amc.tender-won-batch-page/1"
    need(set(v)==keys|({"won_source_packet_sha256"} if won else set()))
    if won:need(type(won_scope) is batch.WonReviewScope and v["won_source_packet_sha256"]==won_scope.source_packet_sha256)
    need((won or v["schema"] == "amc.tender-batch-page/1") and v["actor_id"] == binding.actor_id
         and v["owner_identity_sha256"] == binding.owner_identity_sha256
         and type(v["batch_sha256"]) is str and native.HEX.fullmatch(v["batch_sha256"])
         and type(v["expires_at"]) is int and v["expires_at"] > native.now_ms(now))
    ids = batch._ids(v["ordered_ids"])
    need(type(v["rows"]) is list and len(v["rows"]) == len(ids))
    for i,row in zip(ids,v["rows"],strict=True):
        need(type(row) is dict and set(row)=={
            "approval_id","tool","action","deal_id","expected_revision","expires_at",
            "record_sha256","args_sha256","exact_arguments","title","customer_name",
            "procedure_id","law","current_row_sha256","current","proposed",
        } and row.get("approval_id")==i and row.get("action")==("RECORD_OUTCOME" if won else "RECORD_SUBMITTED"))
        need(all(type(row[key]) is str and native.HEX.fullmatch(row[key])
                 for key in ("record_sha256","args_sha256","current_row_sha256")))
        need(all(batch.bounded_text(row[key],2048) for key in ("title","customer_name","procedure_id")))
        need(type(row["current"]) is dict and set(row["current"])=={
            "submitted","offer_kopecks","submission_date","owner_decision",
            "owner_outcome","reported_contract_state","award_kopecks","reported_contract_kopecks"})
        need(row["current"]["owner_decision"] in ("UNDECIDED","GO")
             and row["current"]["owner_outcome"]=="PENDING"
             and row["current"]["reported_contract_state"] in (None,"SIGNED","EXECUTION")
             and row["current"]["submission_date"] is None)
        _money(row["current"]["offer_kopecks"])
        need(type(row["expires_at"]) is int and row["expires_at"]>=v["expires_at"])

        need(row.get("tool")=="tender_update" and row.get("current",{}).get("submitted") is won)
        need(row.get("proposed")=={**row["current"],**({"owner_outcome":"WON"} if won else {"submitted":True})})
        if won:
            need(row["current"]["reported_contract_state"]=="SIGNED" and row["current"]["award_kopecks"] is None
                 and dict(won_scope.request_preimage_pairs).get(row["args_sha256"])==row["current_row_sha256"])
        need(row["args_sha256"]==batch.sha(batch.encode(row["exact_arguments"])))
        c=batch.lifecycle_args(row["exact_arguments"])
        need(c["operation"]==row["action"])
        need(row["deal_id"]==c["deal_id"] and row["expected_revision"]==c["expected_revision"])
    return v


def _host(host):
    need(type(host) is str and HOST.fullmatch(host))
    return "https://"+host


def _mac(secret,binding,host,form):
    need(type(secret) is bytes and len(secret)==32)
    payload = [
        "amc.batch-csrf/1", binding.owner_identity_sha256, binding.actor_id,
        "POST", PATH, _host(host), form["batch_sha256"], form["page_sha256"],
        form["expires_at"], form["selected_ids"], form["nonce"], DECISION,
    ]
    return hmac.new(secret,batch.encode(payload),hashlib.sha256).hexdigest()


def issue_form(page,binding,held_page_digest,host,secret,now,*,won_scope=None):
    """Synthetic form proposal; no native ticket or browser-owner credential."""
    v = _page(page,binding,held_page_digest,now,won_scope=won_scope)
    f = {"batch_sha256":v["batch_sha256"],"page_sha256":held_page_digest,
         "expires_at":str(v["expires_at"]),"selected_ids":",".join(v["ordered_ids"]),
         "nonce":secrets.token_hex(16)}
    return {**f,"csrf":_mac(secret,binding,host,f)}


def candidate_headers():
    # Same-origin established by A5 repair; preserve strict Origin POST check.
    return {"Cache-Control":"no-store","X-Content-Type-Options":"nosniff",
            "X-Frame-Options":"DENY","Referrer-Policy":"same-origin",
            "Content-Security-Policy":"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"}



def validate_form_binding(raw,*,page,held_page_digest,held_batch_digest,binding,host,secret,
                          host_headers,origin_headers,method,path,content_type,now,won_scope=None):
    """Exact unprivileged form check before any native or registry read."""
    need(method=="POST" and path==PATH and content_type=="application/x-www-form-urlencoded")
    need(type(host_headers) in (list,tuple) and tuple(host_headers)==(host,))
    need(type(origin_headers) in (list,tuple) and tuple(origin_headers)==(_host(host),))
    need(type(raw) is bytes and 0<len(raw)<=MAX_FORM_BYTES)
    try:
        f=native._pairs(raw.decode("utf-8"),MAX_FORM_BYTES,len(FORM_KEYS))
    except UnicodeError:
        raise native.ApprovalFormError("Invalid exact batch form") from None
    need(set(f)==FORM_KEYS and f["decision"]==DECISION)
    v=_page(page,binding,held_page_digest,now,won_scope=won_scope)
    need(f["batch_sha256"]==v["batch_sha256"]==held_batch_digest
         and f["page_sha256"]==held_page_digest and f["expires_at"]==str(v["expires_at"])
         and f["selected_ids"]==",".join(v["ordered_ids"])
         and native.NONCE.fullmatch(f["nonce"]) and native.HEX.fullmatch(f["csrf"])
         and hmac.compare_digest(f["csrf"],_mac(secret,binding,host,f)))
    return f, v


def validate_review_form(raw,*,page,held_page_digest,manifest,held_batch_digest,binding,host,secret,
                         host_headers,origin_headers,method,path,content_type,fresh_reviews,current_rows,now,won_scope=None):
    """Preflight after real owner-auth; returns no native approval/context."""
    f,v=validate_form_binding(raw,page=page,held_page_digest=held_page_digest,
        held_batch_digest=held_batch_digest,binding=binding,host=host,secret=secret,
        host_headers=host_headers,origin_headers=origin_headers,method=method,path=path,
        content_type=content_type,now=now,won_scope=won_scope)
    # Labels and full canonical input are freshly re-read, never accepted from
    # form. A race after this preflight is still protected by native CAS.
    fresh_page=build_review_page(manifest,binding,held_batch_digest,current_rows,now,won_scope=won_scope)
    need(fresh_page.raw==page.raw)
    match=batch.validate_batch_selection(manifest,binding,held_batch_digest,
        f["selected_ids"].split(","),f["decision"],fresh_reviews,current_rows,now,won_scope=won_scope)
    need(match["state"]=="EXACT_BATCH_SELECTION_MATCHED_NOT_APPROVED")
    return {"state":"FORM_MATCHED_REQUIRES_DURABLE_NONCE_AND_NATIVE_APPROVAL",
            "nonce":f["nonce"],"reviewed_batch_sha256":held_batch_digest,
            "reviewed_page_sha256":held_page_digest,"ordered_ids":list(v["ordered_ids"]),
            "native_approval_required_per_operation":True,"execution_performed":False}


def _html(title,body):
    return (
        '<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
        '<title>'+esc(title)+'</title><style>'
        'body{margin:0;background:#f4f6fa;color:#162339;font:16px system-ui,sans-serif}'
        'main{max-width:1250px;margin:auto;padding:clamp(.75rem,3vw,1.5rem)}'
        'h1{margin:.8rem 0 .4rem;font-size:clamp(1.4rem,4vw,2rem)}'
        'p{line-height:1.45}header,section{background:#fff;border:1px solid #d6deea;border-radius:12px;padding:.75rem;margin:.6rem 0}'
        '.summary{border-left:4px solid #276eb8}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,225px),1fr));gap:.55rem}'
        '.cards section{margin:0;padding:.7rem}.cards p{margin:.3rem 0;line-height:1.25}.card-title{font-size:.95rem;margin:.3rem 0}.small{font-size:.85rem;color:#55657a}'
        '.selected{font-size:.8rem;font-weight:600;background:#eef4ff;color:#174d85;border-radius:5px;padding:.2rem .45rem}'
        '.change{font-weight:600;background:#f0f5fa;padding:.4rem;border-radius:7px;line-height:1.3}'
        'details{margin-top:.4rem}summary{cursor:pointer;color:#125c9d}'
        'pre,code{white-space:pre-wrap;overflow-wrap:anywhere}pre{font-size:.8rem;background:#f1f4f8;padding:.6rem;border-radius:7px}'
        'button{display:block;box-sizing:border-box;max-width:100%;width:100%;border:0;border-radius:8px;padding:.8rem;background:#1765a8;color:white;font:600 1rem system-ui}'
        'a{color:#125c9d}.hold{border-left:4px solid #bf7016}'
        '</style><main><nav><a href="/registry">← Реестр закупок</a> · <a href="/">AMC</a></nav>'
        '<h1>'+esc(title)+'</h1>'+body+'</main></html>'
    )



def render_candidate(page,binding,held_page_digest,host,secret,now,*,issued=None,won_scope=None):
    """One screen, one explicit exact selection; no actual handler is wired."""
    v=_page(page,binding,held_page_digest,now,won_scope=won_scope)
    form=issue_form(page,binding,held_page_digest,host,secret,now,won_scope=won_scope) if issued is None else issued
    # Future trusted adapter stores the exact issued nonce/form before HTML.
    need(type(form) is dict and set(form)==FORM_KEYS-{"decision"})
    need(form["batch_sha256"]==v["batch_sha256"] and form["page_sha256"]==held_page_digest
         and form["expires_at"]==str(v["expires_at"]) and form["selected_ids"]==",".join(v["ordered_ids"])
         and native.NONCE.fullmatch(form["nonce"]) and hmac.compare_digest(form["csrf"],_mac(secret,binding,host,form)))
    cards=[]
    for index,r in enumerate(v["rows"],1):
        cur=r["current"]
        exact=json.dumps(r["exact_arguments"],ensure_ascii=False,indent=2,allow_nan=False)
        is_won=r["action"]=="RECORD_OUTCOME"
        change="Результат: ожидается → победа" if is_won else "Подача заявки: не зафиксирована → зафиксирована"
        cards.append(
            '<section><p class="small"><span class="selected">Включено '+str(index)+'/'+str(len(v["rows"]))+'</span></p>'
            '<h2 class="card-title">'+esc(r["title"])+'</h2>'
            '<p class="small">'+esc(r["customer_name"])+'<br>Закупка № '+esc(r["procedure_id"])+'<br>Карточка <code>'+esc(r["deal_id"])+'</code>, ревизия '+esc(r["expected_revision"])+'</p>'
            '<p class="change">'+esc(change)+'</p>'
            '<p class="small">Цена подачи без изменений: '+esc(rubles(cur["offer_kopecks"]))+'<br>Дата подачи: не указана, не меняется<br>'
            +esc(LABEL[cur["owner_decision"]])+' · '+esc(LABEL[cur["owner_outcome"]])+'<br>'
            'Договор: '+esc(LABEL.get(cur["reported_contract_state"],"Не зафиксирован"))+' (без изменений)'
            +('<br>Цена договора: '+esc(rubles(cur["reported_contract_kopecks"]))+' · Цена победителя: не указана' if is_won else '')+'</p>'
            '<p class="small">Действует до '+esc(when(r["expires_at"]))+'</p>'
            '<details><summary>Точная операция и контрольные суммы</summary>'
            '<p class="small">'+esc(r["action"])+' · '+esc(r["tool"])+'<br>ID ARC: <code>'+esc(r["approval_id"])+'</code><br>'
            'SHA записи: <code>'+esc(r["record_sha256"])+'</code><br>SHA аргументов: <code>'+esc(r["args_sha256"])+'</code><br>'
            'SHA текущей карточки: <code>'+esc(r["current_row_sha256"])+'</code></p>'
            '<pre>'+esc(exact)+'</pre></details></section>'
        )
    hidden=''.join('<input type="hidden" name="'+esc(k)+'" value="'+esc(val)+'">' for k,val in form.items())
    n=str(len(cards))
    exact_n=n+(" точные операции" if 2<=len(cards)<=4 else " точных операций")
    summary=("Записать ранее подтверждённые владельцем победы по подписанным договорам. Цена победителя, дата и место остаются неизвестными. Цена подачи, договор и решение не меняются. AWM не запускается."
             if v["schema"]=="amc.tender-won-batch-page/1" else
             "Записать ранее сообщённую подачу заявки в реестр. Цена, дата, решение и результат участия не меняются. Заявки на площадки не отправляются.")
    return _html("Подтверждение "+n+" операций",
       '<header class="summary"><strong>Выбраны все '+exact_n+'.</strong>'
       '<p>'+esc(summary)+'</p>'
       '<p class="small">Пакет действует до '+esc(when(v["expires_at"]))+' · Это разрешение на точные действия, не их выполнение.</p></header>'
       '<div class="cards">'+''.join(cards)+'</div>'
       '<section><p>Одним подтверждением вы выбираете именно перечисленные '+exact_n+'. Для каждой сохраняется отдельное одноразовое разрешение ARC.</p>'
       '<form method="post" action="'+PATH+'">'+hidden+'<button name="decision" value="'+DECISION+'">Подтвердить все '+exact_n+'</button></form>'
       '<p><a href="/registry">Не подтверждать, вернуться к реестру</a></p></section>')


def render_receipt_candidate(manifest,binding,held_batch_digest,page,held_page_digest,attempts,*,reviewed_at,now,won_scope=None):
    """Historical partial-result view; a confirmed approval isn't a write."""
    v=_page(page,binding,held_page_digest,reviewed_at,won_scope=won_scope)
    need(v["batch_sha256"]==held_batch_digest)
    result=batch.reconcile_native_receipts(manifest,binding,held_batch_digest,attempts,
                                           reviewed_at=reviewed_at,now=now,won_scope=won_scope)
    rows=[]
    for p,r in zip(v["rows"],result["rows"],strict=True):
        need(p["approval_id"]==r["approval_id"] and p["deal_id"]==r["deal_id"])
        rows.append('<section><strong>'+esc(p["customer_name"])+' · '+esc(p["procedure_id"])+'</strong>'
                    '<p>'+esc(RECEIPT[r["state"]])+'</p></section>')
    total=len(rows)
    prefix=str(result["confirmed_approval_receipts"])+"/"+str(total)+" разрешений ARC подтверждено."
    warning=(
        "Работа с карточками ещё не выполнена."
        if result["state"]=="ALL_NATIVE_APPROVAL_RECEIPTS_CONFIRMED_NOT_EXECUTED" else
        "Пакет просрочен или подтверждён не полностью. Выполнение остановлено до сверки; автоматических повторов нет."
    )
    return _html("Итог проверки разрешений",'<header class="hold"><strong>'+esc(prefix)+'</strong><p>'
                 +esc(warning)+'</p><p>Ни одна карточка не считается изменённой по этим разрешениям.</p></header>'
                 +''.join(rows))
