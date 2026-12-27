"""Private AMC roadmap table for an independently source-validated dated projection."""
from collections import Counter
from datetime import datetime,timedelta,timezone
import html,re
from tools.company_mc_owner_roadmap_tasks import TASK_IDS,REQ_IDS,STATES,SCHEMA,SOURCE_SCHEMA,BOARD_PATH,LEDGER_PATH

POLICY_SCHEMA="company.mc.owner-roadmap-view-policy/1"
FILES={"owner-amc-roadmap-board.md","owner-amc-roadmap-ledger.json","owner-amc-roadmap-receipt.json","owner-amc-roadmap-projection.json"}
MSK=timezone(timedelta(hours=3))
MARKERS={"open":"Открыта","checked_unverified":"Отмечена, приёмка не подтверждена","unknown_marker":"Неизвестна","unknown_duplicate_id":"Неоднозначна"}
LEDGER={"open":"открыта","in_progress":"в работе","implemented":"реализована","blocked":"заблокирована",
 "waiting_external":"ожидает внешний результат","deferred":"отложена","verified":"отмечена в реестре как проверенная",
 "cancelled":"отменена","superseded":"заменена"}
HINTS={"RECONCILE_LITERAL_DEPENDENCIES":"Уточнить записанные зависимости.",
 "REVIEW_OPEN_PREREQUISITE_MARKERS":"Проверить и завершить открытые предпосылки.",
 "VERIFY_CHECKED_PREREQUISITE_EVIDENCE":"Проверить доказательства отмеченных предпосылок.",
 "CHECK_AUTHORITY_ACCESS_AND_TASK_EVIDENCE":"Проверить доступ, полномочия и доказательства задачи."}
FLAGS=("complete_company_coverage","remote_current_verified","actual_acceptance_verified","authority_access_freshness_assessed","execution_authorized")
ROW_KEYS={"task_id","title","source_line","milestone","requirements","declared_ledger_state","board_marker_state","declared_evidence_records",
 "direct_prerequisite_ids","literal_reachable_prerequisite_ids","literal_open_prerequisite_ids","literal_checked_unverified_prerequisite_ids",
 "literal_unknown_prerequisite_ids","literal_structural_observation","review_hint","actual_operational_readiness","actual_acceptance_verified","execution_authorized"}


def require(ok):
    if not ok:raise ValueError("unverified roadmap view")


def pin(x):return type(x) is str and re.fullmatch("[a-f0-9]{64}",x) is not None


def validate_policy(p):
    require(type(p) is dict and set(p)=={"schema","files"} and p["schema"]==POLICY_SCHEMA
         and type(p["files"]) is dict and set(p["files"])==FILES and all(pin(x) for x in p["files"].values()))
    return p


def esc(x):return html.escape(x,quote=True)


def _ids(v,allowed):
    require(type(v) is list and all(type(x) is str and x in allowed for x in v) and len(v)==len(set(v)))
    return set(v)


def render_roadmap_section(v,now):
    """Render only authorized consumer data. No readiness/acceptance from markers."""
    require(type(now) is datetime and now.utcoffset() is not None and type(v) is dict and set(v)=={"schema","source","scope","source_status","counts","rows",*FLAGS}
         and v["schema"]==SCHEMA and v["scope"]=="AMC_NATIVE_MC_T001_T021_ONLY"
         and v["source_status"]=="DATED_SOURCE_OBSERVATION" and all(v[k] is False for k in FLAGS))
    source=v["source"]
    require(type(source) is dict and set(source)=={"schema","scope","revision","board_path","board_sha256","ledger_path","ledger_sha256","observed_at_utc"}
          and source["schema"]==SOURCE_SCHEMA and source["scope"]=="SUPPLIED_LOCAL_MAIN_OBSERVATION"
          and source["board_path"]==BOARD_PATH and source["ledger_path"]==LEDGER_PATH
          and type(source["revision"]) is str and re.fullmatch("[0-9a-f]{40}",source["revision"])
          and pin(source["board_sha256"]) and pin(source["ledger_sha256"]))
    at=datetime.fromisoformat(source["observed_at_utc"]);require(at.utcoffset()==timedelta(0) and at<=now)
    rows=v["rows"];require(type(rows) is list and len(rows)==21)
    ids=set();edges=0;board=Counter();declared=Counter();hints=Counter();body=[]
    for r in rows:
        require(type(r) is dict and set(r)==ROW_KEYS and r["task_id"] in TASK_IDS and r["task_id"] not in ids
              and type(r["title"]) is str and 0<len(r["title"].encode())<=4096 and r["title"].isprintable()
              and type(r["source_line"]) is int and r["source_line"]>0 and r["declared_ledger_state"] in STATES
              and r["board_marker_state"] in MARKERS and r["review_hint"] in HINTS
              and r["actual_operational_readiness"]=="UNKNOWN_NOT_ASSESSED" and r["actual_acceptance_verified"] is r["execution_authorized"] is False)
        i=r["task_id"];ids.add(i)
        direct=_ids(r["direct_prerequisite_ids"],TASK_IDS);reach=_ids(r["literal_reachable_prerequisite_ids"],TASK_IDS)
        op=_ids(r["literal_open_prerequisite_ids"],TASK_IDS);ck=_ids(r["literal_checked_unverified_prerequisite_ids"],TASK_IDS);uk=_ids(r["literal_unknown_prerequisite_ids"],TASK_IDS)
        _ids(r["requirements"],REQ_IDS)
        require(direct<=reach and op|ck|uk<=reach and not(op&ck or op&uk or ck&uk))
        edges+=len(direct);board[r["board_marker_state"]]+=1;declared[r["declared_ledger_state"]]+=1;hints[r["review_hint"]]+=1
        direct_text=", ".join(r["direct_prerequisite_ids"]) or "Нет записанных"
        open_text=", ".join(r["literal_open_prerequisite_ids"]) or "Нет открытых отметок"
        title='<strong>'+esc(i)+'</strong><span class="amc-r-title">'+esc(r["title"])+'</span>'
        state=esc(MARKERS[r["board_marker_state"]])+'<span class="amc-r-muted">Реестр: '+esc(LEDGER[r["declared_ledger_state"]])+'</span>'
        deps='<span>Прямые: '+esc(direct_text)+'</span><span class="amc-r-muted">Открытые по цепочке ('+str(len(op))+'): '+esc(open_text)+'</span>'
        if ck:deps+='<span class="amc-r-muted">Отмеченные, приёмка не доказана: '+esc(", ".join(r["literal_checked_unverified_prerequisite_ids"]))+'</span>'
        if uk:deps+='<span class="amc-r-muted">Неизвестные отметки: '+esc(", ".join(r["literal_unknown_prerequisite_ids"]))+'</span>'
        action=esc(HINTS[r["review_hint"]])+'<span class="amc-r-muted">Фактическая готовность: не оценена.</span>'
        def cell(label,value):return '<td role="cell"><span class="amc-r-mobile-label" aria-hidden="true">'+label+'</span><span class="amc-r-value">'+value+'</span></td>'
        body.append('<tr role="row"><th scope="row" role="rowheader">'+title+'</th>'+cell("Отметка",state)+cell("Предпосылки",deps)+cell("Следующая проверка",action)+'</tr>')
    require(ids==TASK_IDS and v["counts"]=={"registered_tasks":21,"board_markers":dict(sorted(board.items())),
            "declared_ledger_states":dict(sorted(declared.items())),"literal_dependency_edges":edges,
            "review_hints":dict(sorted(hints.items())),"actual_operational_readiness_unknown":21})
    when=at.astimezone(MSK).strftime("%d.%m.%Y %H:%M МСК")
    caption="Локальная сверка "+when+": зарегистрировано 21, открытых отметок "+str(board.get("open",0))+". "
    caption+="Фактическая готовность и приёмка не подтверждены ни для одной задачи."
    return ('<section id="amc-roadmap" class="amc-panel"><details><summary>Дорожная карта AMC · 21 задача</summary>'
         '<p>'+esc(caption)+'</p><p class="amc-r-muted">Зависимости — записанные связи, не автоматическая блокировка или разрешение исполнения. Состояние удалённого репозитория не подтверждалось, сведения относятся к указанной локальной сверке.</p>'
         '<div class="amc-r-scroll"><table class="amc-r-table" role="table"><thead role="rowgroup"><tr role="row">'
         '<th scope="col" role="columnheader">Задача</th><th scope="col" role="columnheader">Отметка доски</th><th scope="col" role="columnheader">Предпосылки</th><th scope="col" role="columnheader">Следующая проверка</th>'
         '</tr></thead><tbody role="rowgroup">'+''.join(body)+'</tbody></table></div></details></section>')

CSS="""
#amc-roadmap summary{font-weight:680;font-size:1.16rem;cursor:pointer;padding:.7em 0}
#amc-roadmap .amc-r-muted{display:block;color:#657484;font-size:.87rem;margin:.3em 0}
#amc-roadmap .amc-r-scroll{overflow-x:auto;border:1px solid #dbe5e5;border-radius:9px}
#amc-roadmap .amc-r-table{width:100%;min-width:820px;border-collapse:collapse;text-align:left}
#amc-roadmap .amc-r-table td,#amc-roadmap .amc-r-table th{padding:10px;border-bottom:1px solid #e4e9ed;vertical-align:top}
#amc-roadmap .amc-r-table thead{background:#eef5f5}
#amc-roadmap .amc-r-title{display:block;font-weight:550;margin-top:.25em}
#amc-roadmap .amc-r-mobile-label{display:none}
@media(max-width:600px){
#amc-roadmap .amc-r-scroll{overflow:visible;border:0}
#amc-roadmap .amc-r-table{display:block;min-width:0;width:100%}
#amc-roadmap .amc-r-table thead{position:absolute;width:1px;height:1px;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);clip-path:inset(50%);white-space:nowrap}
#amc-roadmap .amc-r-table tbody{display:grid;gap:10px}
#amc-roadmap .amc-r-table tbody tr{display:block;border:1px solid #dbe5e5;border-radius:10px;overflow:hidden}
#amc-roadmap .amc-r-table tbody th{display:block;background:#eef5f4}
#amc-roadmap .amc-r-table tbody td{display:block;overflow-wrap:anywhere}
#amc-roadmap .amc-r-table tbody td:last-child{border:0}
#amc-roadmap .amc-r-mobile-label{display:block;color:#647381;font-size:.82rem;font-weight:650;margin-bottom:.2em}
}
"""
