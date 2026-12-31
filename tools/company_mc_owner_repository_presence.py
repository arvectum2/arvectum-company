"""Dated owner-visible repository presence. Never infer milestone acceptance."""
from collections import Counter
from datetime import datetime,timedelta,timezone
import html,json,re

SCHEMA="company.mc.owner-repository-presence/1"
MSK=timezone(timedelta(hours=3))
PRESENCE={
 "CONFIRMED_PRESENT":"Репозиторий подтверждён",
 "LINKED_NOT_VERIFIED":"Привязка есть; наличие не подтверждено",
 "UNLINKED":"Привязка к репозиторию пока не подтверждена",
 "UNKNOWN":"Наличие репозитория не проверено"}
BASIS={
 "PUBLIC_REMOTE_MAIN":"Публичный main",
 "AUTHORIZED_PRIVATE_REMOTE_MAIN":"Закрытый main, доступ подтверждён",
 "LOCAL_MAIN":"Локальный основной Git",
 "LOCAL_CASE_BRANCH":"Локальная рабочая ветка",
 "ISOLATED_REVIEW":"Локальный изолированный Git",
 "DESIGN_BRANCH":"Отдельная ветка проектирования",
 "HELD_REFERENCE":"Архивный Git; текущий источник не установлен",
 "NONE":"Проверенный источник не установлен"}
WATCH={
 "LEGACY35":"Исходный охват 35",
 "LEGACY35_PLUS43_AWAITING_PAIR":"Исходный охват 35 и дополнительные источники 43; на дату сверки первая пара ожидалась",
 "SEPARATE_AWM":"Отдельный контур AWM",
 "NOT_ADMITTED":"Не внесён в этот автоматический обход"}
ROUTE={
 "EXISTING_PUBLIC_READ":"Следующая сверка: существующий публичный источник",
 "AUTHORIZED_PRIVATE_READ":"Следующая сверка: авторизованное чтение закрытого Git (не подтверждает включение в обход)",
 "LOCAL_GIT_READ":"Следующая сверка: локальный Git",
 "DESIGN_BRANCH_READ":"Следующая сверка: ветка проектирования",
 "HELD_REFERENCE_ONLY":"Следующая сверка: требуется живой источник; есть историческая ссылка",
 "SEPARATE_AWM_READ":"Следующая сверка: отдельная панель AWM",
 "NO_CONFIRMED_ROUTE":"Следующая сверка: источник ещё не связан"}
FLAGS=("actual_acceptance_verified","execution_authorized","current_milestone_status_inferred")
ROW={"label","project_id","repository_presence","source_basis","source_observed_at_utc","watcher_scope",
     "expanded_refs_added","next_read_route","primary_observation_available","current_milestone_status"}


def req(ok):
    if not ok:raise ValueError("unverified repository presence observation")


def pin(s):return type(s) is str and re.fullmatch("[0-9a-f]{64}",s) is not None


def at(s,now):
    req(type(now) is datetime and now.utcoffset() is not None and type(s) is str and s.endswith(("Z","+00:00")))
    t=datetime.fromisoformat(s);req(t.utcoffset()==timedelta(0) and t<=now);return t


def project_rows(projects):
    req(type(projects) is dict and projects.get("projects")==23 and type(projects.get("rows")) is list and len(projects["rows"])==23)
    out={r["label"]:r for r in projects["rows"]}
    req(len(out)==23 and "AWM" in out and all(type(x) is str and x.isprintable() and 0<len(x)<=150 for x in out));return out


def validate(value,projects,now):
    """Consumer shape/identity checks in addition to the upstream registry proof."""
    by_label=project_rows(projects)
    req(type(value) is dict and set(value)=={"schema","observed_at_utc","source_registry_sha256","rows",*FLAGS}
         and value["schema"]==SCHEMA and pin(value["source_registry_sha256"]) and all(value[k] is False for k in FLAGS))
    point=at(value["observed_at_utc"],now);rows=value["rows"];req(type(rows) is list and len(rows)==23)
    seen=set();expanded=0
    for r in rows:
        req(type(r) is dict and set(r)==ROW and type(r["label"]) is str and r["label"] in by_label and r["label"] not in seen
             and r["project_id"]=="review-project:"+json.dumps(r["label"],ensure_ascii=False)
             and r["repository_presence"] in PRESENCE and r["source_basis"] in BASIS and r["watcher_scope"] in WATCH and r["next_read_route"] in ROUTE
             and type(r["primary_observation_available"]) is bool and r["primary_observation_available"]==(by_label[r["label"]]["primary"] is not None)
             and r["current_milestone_status"]=="UNKNOWN_NOT_ASSESSED")
        seen.add(r["label"]);when=r["source_observed_at_utc"];n=r["expanded_refs_added"]
        req(type(n) is int and 0<=n<=8)
        if when is not None:at(when,point)
        if r["repository_presence"]=="CONFIRMED_PRESENT":
            req(when is not None and r["source_basis"]!="NONE")
        elif r["repository_presence"]=="LINKED_NOT_VERIFIED":
            req(r["source_basis"] in ("HELD_REFERENCE","NONE"))
        else:req(when is None and r["source_basis"]=="NONE")
        if r["source_basis"]=="NONE":req(when is None)
        if r["watcher_scope"]=="LEGACY35_PLUS43_AWAITING_PAIR":req(n>0)
        else:req(n==0)
        expanded+=n
        if r["label"]=="AWM":req(r["watcher_scope"]=="SEPARATE_AWM")
        else:req(r["watcher_scope"]!="SEPARATE_AWM")
    req(seen==set(by_label) and expanded==8 and sum(r["expanded_refs_added"]>0 for r in rows)==7)
    return value


def render_section(value,project_view,now,*,calculator_archive=None,calculator_archive_unavailable=False):
    by_label=project_rows(project_view);validate(value,project_view,now)
    req(type(calculator_archive_unavailable) is bool and not (calculator_archive_unavailable and calculator_archive is not None))
    if calculator_archive is not None:
        from tools.company_mc_owner_calculator_archive import validate as validate_archive
        validate_archive(calculator_archive,now);req(calculator_archive["label"] in by_label)
    esc=lambda x:html.escape(x,quote=True)
    date=lambda t:at(t,now).astimezone(MSK).strftime("%d.%m.%Y %H:%M МСК")
    repo_rows=value["rows"];counts=Counter(r["repository_presence"] for r in repo_rows)
    lead="Подтверждено наличие репозиториев у "+str(counts["CONFIRMED_PRESENT"])+" из 23 проектов. Связь с репозиториями без подтверждённого наличия: "+str(counts["LINKED_NOT_VERIFIED"])+"."
    out=['<section id="amc-repository-presence" class="amc-panel"><details><summary>Репозитории · '+str(counts["CONFIRMED_PRESENT"])+'/23 подтверждено</summary>',
         '<p>'+esc(lead)+' Сверка '+esc(date(value["observed_at_utc"]))+'.</p>',
         '<p class="amc-muted">Наличие репозитория, охват наблюдения и отметки о задачах — разные сведения. Изолированный Git или проектная ветка подтверждают существование источника, но не актуальный канонический main. Репозиторий может быть доступен, даже если свежая сверка этапа ещё не подтверждена.</p>',
         '<ul class="amc-repository-list">']
    for r in repo_rows:
        p=by_label[r["label"]];has_task_observation=bool(p.get("primary") or p.get("local_pilot") or p.get("supplements"))
        task=("Есть датированные отметки источников задач; фактическая готовность этапа не подтверждена." if has_task_observation
              else "Датированная сверка задач не подтверждена; это не говорит об отсутствии репозитория.")
        stamp=("Дата сверки наличия: "+date(r["source_observed_at_utc"]) if r["source_observed_at_utc"] is not None else "Дата проверки наличия не подтверждена")
        scope=WATCH[r["watcher_scope"]]+(" · +"+str(r["expanded_refs_added"]) if r["expanded_refs_added"] else "")
        extra=""
        if r["label"]=="Калькулятор закупок":
            if calculator_archive is not None:
                req(r["repository_presence"]=="CONFIRMED_PRESENT" and r["source_basis"]=="HELD_REFERENCE")
                from tools.company_mc_owner_calculator_archive import render_extra
                extra=render_extra(calculator_archive,now)
            elif calculator_archive_unavailable:
                extra='<span class="amc-muted">Дополнительная датированная проверка архива не подтверждена.</span>'
        out.append('<li><strong>'+esc(r["label"])+'</strong><span>'+esc(PRESENCE[r["repository_presence"]])+'</span><span>'+esc(BASIS[r["source_basis"]])+' · '+esc(stamp)+'</span><span>'+esc(scope)+'</span><span>'+esc(ROUTE[r["next_read_route"]])+'</span>'+extra+'<span class="amc-muted">'+esc(task)+'</span></li>')
    out.append('</ul></details></section>');return ''.join(out)


CSS="""
#amc-repository-presence summary{font-weight:680;font-size:1.16rem;cursor:pointer;padding:.7em 0}
.amc-repository-list{list-style:none;margin:1em 0;padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,250px),1fr));gap:8px}
.amc-repository-list li{border:1px solid #d9e3e6;border-radius:8px;padding:10px;min-width:0;overflow-wrap:anywhere}
.amc-repository-list li span{display:block;margin:.25em 0;font-size:.88rem}
"""
