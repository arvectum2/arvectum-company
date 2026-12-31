"""Private project-source detail view; projections, never primary/task promotion."""
from datetime import datetime, timedelta, timezone
import hashlib
import html
import json
import re

MSK=timezone(timedelta(hours=3))
_CONTEXT={
 "UNVERIFIED_SHARED_REPOSITORY_SCOPE":"Материалы конкретного проекта локальные; не считать общую дорожную карту источником проекта.",
 "NO_CONFIGURED_PUBLIC_ORIGIN_AND_KNOWN_REMOTE_UNAVAILABLE":"Локальная сверка 1С есть; исправление ссылки ожидает принятия.",
 "HELD_ARCHIVE_NOT_CURRENT_PUBLIC_MAIN":"Сохранён исторический архив (KEEP_IN_PLACE), не текущая активная разработка.",
 "DESIGN_BRANCH_NOT_MAIN":"Исходники дизайн-ветки, а не main.",
 "VERIFIED_PRIVATE_REMOTE_MAIN_NOT_ADMITTED_TO_PUBLIC_PRIMARY_SCOPE":"Приватный main проверен отдельно; не включён в публичную первичную сверку."
}


def _require(ok, msg):
    if not ok:
        raise ValueError(msg)


def _decode(raw,pin):
    _require(type(raw) is bytes and 0<len(raw)<=262144 and type(pin) is str
             and re.fullmatch("[0-9a-f]{64}",pin) and hashlib.sha256(raw).hexdigest()==pin,
             "source digest")
    def unique(pairs):
        obj={}
        for key,value in pairs:
            _require(key not in obj,"duplicate key")
            obj[key]=value
        return obj
    def invalid(_):
        raise ValueError("nonfinite input")
    return json.loads(raw,object_pairs_hook=unique,parse_constant=invalid)


def _time(value,now):
    _require(type(value) is str and value.endswith(("Z","+00:00")),"UTC source time")
    x=datetime.fromisoformat(value)
    _require(x.utcoffset()==timedelta(0) and x<=now,"source time ahead")
    return x


def _count(value):
    _require(value is None or type(value) is int and 0<=value<=1000000,"bounded count")
    return value


def _byid(rows,expected):
    _require(type(rows) is list and len(rows)==expected,"row count")
    out={}
    for x in rows:
        pid=x.get("project_id");label=x.get("label")
        _require(type(pid) is str and type(label) is str and 0<len(label)<=150
                 and not any(ord(c)<32 for c in label)
                 and pid=="review-project:"+json.dumps(label,ensure_ascii=False)
                 and pid not in out,"project identity")
        out[pid]=x
    return out


def _metric(c,boards,unchecked):
    _require(type(c) is dict,"count shape")
    return {"boards":_count(boards),"open":_count(c[unchecked]),
            "unparsed":_count(c["unparsed_marker_rows"])}


def _false_fields(obj,keys):
    _require(all(obj.get(k) is False for k in keys),"scope or acceptance flag")


def _hex(value,n):
    return type(value) is str and re.fullmatch("[0-9a-f]{%d}"%n,value) is not None


def _public_report(raw,pin,now):
    d=_decode(raw,pin)
    _require(d["schema"]=="company.amc.current-public-native-boards-reconciliation/1"
             and d["project_count"]==7 and d["board_count"]==8
             and _hex(d["inventory_sha256"],64),"public evidence scope")
    _false_fields(d,("approved_inventory_changed","live_integration_changed","raw_text_stored"))
    observed=_time(d["observed_at"],now)
    rows=d["projects"];_require(type(rows) is list and len(rows)==7,"public evidence count")
    out={}; all_boards=set()
    for r in rows:
        pid=r["project_id"];label=r["project_label"]; boards=r["boards"]
        _require(type(label) is str and pid=="review-project:"+json.dumps(label,ensure_ascii=False)
                 and pid not in out and r["source_scope"]=="public_remote_main_observed"
                 and _hex(r["current_revision"],40) and type(r["repo"]) is str
                 and type(boards) is list and len(boards)==r["newly_observed_boards"]>0
                 and r["prior_approved_boards"]==0,"public project evidence")
        _false_fields(r,("actual_acceptance_verified","formal_primary_promoted"))
        total=unparsed=0
        for b in boards:
            _require(b["main"]==r["current_revision"] and b["repo"]==r["repo"]
                     and b["source_scope"]==r["source_scope"] and _hex(b["sha"],40)
                     and _hex(b["sha256"],64) and type(b["path"]) is str
                     and type(b["remote"]) is str and type(b["bytes"]) is int and b["bytes"]>0,
                     "public board evidence")
            _false_fields(b,("actual_acceptance_verified","prior_primary_scope_changed"))
            key=(b["remote"],b["path"]);_require(key not in all_boards,"duplicate public board")
            all_boards.add(key)
            _require(all(x["remote"]==b["remote"] for x in boards),"public remote mismatch")
            total+=_count(b["counts"].get("open",0));unparsed+=_count(b["unparsed_markers"])
        _require(total==_count(r["counts"].get("open",0)),"public marker mismatch")
        out[pid]={"source_id":boards[0]["remote"],"source_commit":r["current_revision"],
                  "counts":{"native_boards":len(boards),"open_markers":total,
                            "unparsed_marker_rows":unparsed},"label":label}
    _require(len(all_boards)==8,"public board total")
    return observed,out


def build_projection(*, report_raw,report_pin,reconciliation_raw,reconciliation_pin,
                     supplement_raw,supplement_pin,public_raw,public_pin,now):
    """Four separately pinned artifacts, sanitized bounded metadata only; no file/network/UI."""
    _require(type(now) is datetime and now.utcoffset() is not None,"explicit clock")
    report=_decode(report_raw,report_pin)
    owner=_decode(reconciliation_raw,reconciliation_pin)
    supplement=_decode(supplement_raw,supplement_pin)
    _require(owner["schema"]=="company.amc.private-owner-supplement-and-source-gap-reconciliation/1"
             and owner["source_pins"]["supplemental_reconciliation"]==supplement_pin
             and supplement["schema"]=="company.amc.private-supplement-reconciliation/1"
             and supplement["prior_report_input_sha256"]==report_pin,
             "artifact scope mismatch")
    _false_fields(owner,("production_changed","primary_inventory_modified","complete_company_coverage",
                         "actual_acceptance_verified","execution_authorized"))
    _require(owner["scope_counts"]=={"existing_project_identities":23,"supplemental_observations":10,
              "noncanonical_context_rows":5,"primary_promotions":0},"owner scope")
    _require(supplement["primary_inventory_unchanged"] is True and supplement["prior_projection_unchanged"] is True,
             "supplement altered prior source")
    _false_fields(supplement["projection"],("local_counts_modified","actual_acceptance_verified","complete_company_coverage"))
    cards=_byid(owner["projects"],23); extras=_byid(supplement["projection"]["cards"],23)
    official=_byid(report["projection"]["cards"],23)
    _require(set(cards)==set(extras)==set(official),"different project sets")
    primary=report["current_refresh"]["primary"]
    known=_byid(primary["rows"],9);unknown=_byid(primary["unrefreshed_rows"],14)
    _require(not set(known)&set(unknown) and set(known)|set(unknown)==set(cards),"primary coverage")
    loc=report["local_board_review"]["report"]
    _false_fields(loc,("actual_acceptance_verified","complete_company_coverage","execution_authorized","remote_current_verified"))
    review=loc["receipt_review"]
    sums={x["project_id"]:x for x in review["project_scope_summaries"]}
    _require(len(sums)==3 and len(review["source_results"])==41 and set(sums)<=set(cards),"local scope")
    local={}
    for pid,row in sums.items():
        results=[x for x in review["source_results"] if x["project_id"]==pid]
        _require(len(results)==row["expected_prior_paths"]==row["counted_paths"]
                 and row["paths_without_recomputed_counts"]==0
                 and all(x["counts"] is not None for x in results),"local partial counts unverified")
        _require(len({x["path"] for x in results})==len(results)
                 and all(_count(x["counts"]["open"]) is not None and
                         _count(x["counts"]["unparsed_marker_rows"]) is not None for x in results)
                 and all(sum(x["counts"][k] for x in results)==row["counts"][k]
                         for k in ("open","unparsed_marker_rows")),"local metric mismatch")
        dt=[_time(x["supplied_observed_utc"],now) for x in results]
        local[pid]=dict(at=max(dt).isoformat(),first_at=min(dt).isoformat(),**_metric(row["counts"],len(results),"open"))
    _require(sum(x["boards"] for x in local.values())==41,"local board count")
    newest=supplement["new_current_source_report_sha256"]
    source_time,public_rows=_public_report(public_raw,public_pin,now)
    _require(_hex(newest,64) and newest==public_pin and
             _time(supplement["as_of"],now)==source_time,"public source pin or observation time")
    observed_public=set()
    _time(owner["observed_at"],now)
    rows=[];fresh=historic=contexts=0
    for pid,c in cards.items():
        label=c["label"]
        _require(label==official[pid]["label"]==extras[pid]["label"] and c["canonical_primary_modified"] is False,
                 "canonical identity changed")
        p=known.get(pid)
        if p:
            _false_fields(p,("actual_acceptance_verified","complete_project_coverage"))
            _require(p["source_scope"]=="prior_pinned_native_boards_at_observed_public_remote_main","incorrect primary scope")
            pvalue=dict(at=_time(p["observed_utc"],now).isoformat(),**_metric(p["counts"],p["counts"]["native_boards"],"open"))
        else:
            _require(unknown[pid]["current_counts"] is None and unknown[pid]["current_observation"] is None,"invented primary")
            pvalue=None
        opts=c["supplemental_scopes"]
        _require(opts==extras[pid]["supplements"],"supplement row mismatch")
        subs=[]
        for x in opts:
            _require(_hex(x["source_report_sha256"],64),"supplement source pin")
            is_fresh=x["source_report_sha256"]==newest
            if is_fresh:
                evidence=public_rows.get(pid);_require(evidence is not None and pid not in observed_public
                        and label==evidence["label"] and x["project_id"]==pid
                        and x["source_scope"]=="public_remote_main_observed"
                        and all(x[k]==evidence[k] for k in ("source_id","source_commit"))
                        and all(x["counts"][k]==v for k,v in evidence["counts"].items()),
                        "public row not supported by source evidence")
                observed_public.add(pid)
            fresh+=int(is_fresh);historic+=int(not is_fresh)
            count=x["counts"]
            subs.append(dict(kind="recent_public" if is_fresh else "retained_historical",
                        at=source_time.isoformat() if is_fresh else None,
                        **_metric(count,count["native_boards"],"open_markers")))
        context=c.get("noncanonical_context")
        cv=None
        if context is not None:
            _require(context["canonical_status"] in _CONTEXT,"unexpected private context")
            cv=context["canonical_status"];contexts+=1
        rows.append({"label":label,"primary":pvalue,"local_pilot":local.get(pid),"supplements":subs,"context":cv})
    _require((fresh,historic,contexts)==(7,3,5) and observed_public==set(public_rows),
             "supplement coverage drift")
    return {"schema":"company.mc.owner-project-sources-view/1","projects":len(rows),
            "dated_primary_projects":9,"local_pilot_projects":3,"recent_public_supplements":7,
            "historical_supplements":3,"noncanonical_contexts":5,"rows":sorted(rows,key=lambda x:x["label"].casefold()),
            "actual_acceptance_verified":False,"complete_company_coverage":False,"primary_promotions":0}


def _stamp(value):
    if value is None:
        return "дата не подтверждена"
    return datetime.fromisoformat(value).astimezone(MSK).strftime("%d.%m %H:%M МСК")


def _render_metric(v,label):
    if v is None:
        return '<span class="amc-tag amc-muted">Нет подтверждённой записи</span>'
    def value(x):
        return str(_count(x)) if x is not None else "—"
    return ('<span class="amc-tag">'+html.escape(label)+'</span>'
            '<span class="amc-numbers">Открытых отметок: '+value(v["open"])+
            '; досок: '+value(v["boards"])+'; не разобрано: '+value(v["unparsed"])+'</span>'
            '<span class="amc-date">'+html.escape(("Последнее наблюдение: " if "first_at" in v else "")+_stamp(v["at"]))+'</span>')


# Owner-facing source review, not a portfolio execution/acceptance traffic light.
_REVIEW_GROUPS=(
    ("review","Требуется сверка источника"),
    ("unknown","Нет свежей сверки"),
    ("delegated","Сверка в другом контуре"),
    ("unchanged","Источник без изменений"),
    ("archive","Исторический контур"),
    ("awm","AWM — отдельная панель"),
)
_REVIEW_SIGNAL={
    "changed_source_review_required":("review","Сверить новую версию дорожной карты или доски"),
    "unscoped_repo_activity_review":("review","Проверить, относится ли изменение репозитория к проекту"),
    "incomplete_source_evidence":("review","Восстановить подтверждение источника"),
    "existing_os_collector_review_required":("delegated","Открыть результаты коллектора ОС"),
    "observed_source_unchanged":("unchanged","Новых изменений в отслеживаемом источнике не обнаружено"),
}


def _source_anchor(label):
    return "amc-project-source-"+hashlib.sha256(label.encode("utf-8")).hexdigest()


def _review_index(rows,watch,watch_rows,stale):
    """Group the exact validated project identities by source-review action only."""
    groups={key:[] for key,_ in _REVIEW_GROUPS}
    observed=watch is not None and watch["state"]=="OBSERVED" and not stale
    if watch is None:
        freshness="Автоматическая сверка не подключена."
    elif watch["last_observed_at"] is None:
        freshness="Последняя сверка не подтверждена."
    else:
        at=_stamp(watch["last_observed_at"])
        freshness=("Свежая сверка источников: "+at+"." if observed else
                   "Последняя историческая сверка: "+at+". Требуется актуализация.")
    for r in rows:
        label=r["label"];sig=watch_rows.get(label)
        if label=="AWM":
            group,action="awm","Статусы обслуживания и договоров в отдельной панели AWM"
        elif observed and sig is not None:
            group,action=_REVIEW_SIGNAL[sig]
        elif r["context"]=="HELD_ARCHIVE_NOT_CURRENT_PUBLIC_MAIN":
            group,action="archive","Сохранённый архив; не считать текущей разработкой"
        else:
            group,action="unknown","Получить свежую сверку источника"
            if stale and sig is not None:
                from tools.company_mc_owner_project_watch import SIGNALS
                action+=". Последнее наблюдение: "+SIGNALS[sig]
        groups[group].append((label,action))
    _require(sum(map(len,groups.values()))==23,"review identity scope")
    out=[]
    for key,title in _REVIEW_GROUPS:
        items=sorted(groups[key],key=lambda pair:(pair[0].casefold(),pair[0]))
        if not items:continue
        body="".join('<li><a href="#'+_source_anchor(label)+'">'+html.escape(label)+'</a><span>'+
                     html.escape(action)+'</span></li>' for label,action in items)
        out.append('<details class="amc-review-group amc-review-'+key+'"'+(" open" if key=="review" else "")+
                   ' data-source-review-group="'+key+'" data-source-review-count="'+str(len(items))+'">'+
                   '<summary><span>'+html.escape(title)+'</span><strong>'+str(len(items))+'</strong></summary>'+
                   '<ul>'+body+'</ul></details>')
    return ('<div id="amc-project-review-index" class="amc-review-index" aria-labelledby="amc-project-review-title">'+
            '<h2 id="amc-project-review-title">Проекты · что проверить</h2>'+
            '<p class="amc-note">'+html.escape(freshness)+' Это состояние источников, а не выполнение проектов.</p>'+
            '<div class="amc-review-groups">'+''.join(out)+'</div>'+
            '<p class="amc-note">23 проекта, каждый в одной группе. Выберите проект для дат и источников ниже. '+
            'Готовность, приёмка и разрешение на работу этой сверкой не устанавливаются.</p></div>')

def render_section(p,project_watch=None,now=None):
    """Safe inline candidate for the existing authenticated owner HTML only."""
    _require(type(p) is dict and p["schema"] in {"company.mc.owner-project-sources-view/1","company.mc.owner-project-sources-view/2"}
             and p["projects"]==len(p["rows"])==23
             and p["primary_promotions"]==0 and p["actual_acceptance_verified"] is False
             and p["complete_company_coverage"] is False,"invalid view projection")
    counts=(p["dated_primary_projects"],p["local_pilot_projects"],p["recent_public_supplements"],p["historical_supplements"],p["noncanonical_contexts"])
    expected=(9,3,7,3,5) if p["schema"].endswith("/1") else (9,3,9,1,5)
    _require(counts==expected,"unexpected view scope")
    derived=(sum(r["primary"] is not None for r in p["rows"]),
             sum(r["local_pilot"] is not None for r in p["rows"]),
             sum(s["kind"]=="recent_public" for r in p["rows"] for s in r["supplements"]),
             sum(s["kind"]=="retained_historical" for r in p["rows"] for s in r["supplements"]),
             sum(r["context"] is not None for r in p["rows"]))
    _require(derived==counts,"mislabeled view totals")
    watch_rows={};watch_head="";watch_note="";watch_stale=False
    if project_watch is not None:
        from tools.company_mc_owner_project_watch import validate_watch,watcher_labels,SIGNALS,watch_is_stale
        validate_watch(project_watch,watcher_labels(p),now)
        watch_stale=watch_is_stale(project_watch,now)
        watch_rows={x["label"]:x["signal"] for x in project_watch["projects"]}
        watch_head='<th scope="col">Автоматическая сверка источника</th>'
        if project_watch["state"]=="OBSERVED":
            prefix=("Автоматическая сверка источников устарела; последнее историческое наблюдение: "
                    if watch_stale else "Последняя автоматическая сверка источников: ")
            watch_note='<p class="amc-note">'+prefix+html.escape(_stamp(project_watch["last_observed_at"]))+'; 22 проекта / 35 закреплённых источников, 5 делегированы. Это наблюдение за источниками, не статус выполнения задач.</p>'
        else:
            watch_note='<p class="amc-note">Автоматическая сверка источников сейчас не подтверждена; последняя подтверждённая дата: '+html.escape(_stamp(project_watch["last_observed_at"]))+'.</p>'
    rows=[];seen=set()
    for r in p["rows"]:
        label=r["label"];_require(type(label) is str and label not in seen and len(label)<=150,"duplicate view label")
        seen.add(label)
        context=r["context"]
        _require(context is None or context in _CONTEXT,"unknown context")
        cells=[_render_metric(r["primary"],"Прошлая первичная сверка"),
               _render_metric(r["local_pilot"],"Отдельная локальная проверка")]
        ss=[]
        for s in r["supplements"]:
            kind=s["kind"];_require(kind in ("recent_public","retained_historical"),"supplement kind")
            ss.append(_render_metric(s,"Публичный main: отдельная сверка" if kind=="recent_public" else "Сохранённая историческая запись"))
        cells.append("<br>".join(ss) if ss else '<span class="amc-muted">Нет дополнительной записи</span>')
        cells.append(html.escape(_CONTEXT[context]) if context else '<span class="amc-muted">—</span>')
        if project_watch is not None:
            if label=="AWM":cells.append('<span class="amc-muted">AWM — отдельный контур.</span>')
            elif label in watch_rows:
                # A non-confirmed/changed/delegated source must not acquire the
                # same positive tint as an observed unchanged source.
                css="amc-tag" if (not watch_stale and watch_rows[label]=="observed_source_unchanged") else "amc-tag amc-muted"
                signal=("Историческая сверка: " if watch_stale else "")+SIGNALS[watch_rows[label]]
                cells.append('<span class="'+css+'">'+html.escape(signal)+'</span><span class="amc-date">'+html.escape(_stamp(project_watch["last_observed_at"]))+'</span>')
            else:cells.append('<span class="amc-muted">Сверка не подтверждена.</span>')
        rows.append('<tr id="'+_source_anchor(label)+'"><th scope="row">'+html.escape(label)+"</th>"+"".join("<td>"+x+"</td>" for x in cells)+"</tr>")
    return '<section id="amc-project-sources">'+_review_index(p["rows"],project_watch,watch_rows,watch_stale)+'''<details open><summary>AMC · Источники по 23 проектам</summary>
<p>Первичная сверка: 9 датированных записей · Локальная проверка: 3 проекта · Отдельные публичные источники: '''+str(counts[2])+''' · Исторические: '''+str(counts[3])+''' · Неканонические пояснения: 5.</p>
<p class="amc-note">Показаны отметки в досках, не принятые задачи. Слои не складываются; даты относятся к самим наблюдениям. Ни одна запись не подтверждает приёмку или полный охват.</p>
'''+watch_note+'''<div class="amc-scroll"><table><thead><tr><th scope="col">Проект</th><th scope="col">Первичный источник</th><th scope="col">Локальная проверка</th><th scope="col">Дополнительный источник</th><th scope="col">Контекст</th>'''+watch_head+'''</tr></thead><tbody>'''+''.join(rows)+'''</tbody></table></div>
<p><a href="#amc-project-review-index">↑ К краткой сводке проектов</a></p></details></section>'''


_CSS="""
#amc-project-sources{font:15px/1.44 system-ui,sans-serif;color:#263342}
#amc-project-sources summary{font-weight:680;font-size:1.16rem;cursor:pointer;padding:.7em 0}
#amc-project-sources .amc-scroll{overflow-x:auto;max-width:100%;border:1px solid #dce3e7;border-radius:12px}
#amc-project-sources table{border-collapse:collapse;width:100%;min-width:920px;text-align:left}
#amc-project-sources th,#amc-project-sources td{padding:11px 12px;border-bottom:1px solid #e4e9ed;vertical-align:top}
#amc-project-sources thead{background:#eff5f5}
#amc-project-sources tbody th{width:150px}
#amc-project-sources td{min-width:170px}
#amc-project-sources .amc-tag{display:inline-block;color:#225e59;background:#e3f1ef;padding:2px 6px;border-radius:6px;font-size:12px;font-weight:620}
#amc-project-sources .amc-muted{color:#606b76;background:none}
#amc-project-sources .amc-numbers,#amc-project-sources .amc-date{display:block;margin-top:4px}
#amc-project-sources .amc-date,#amc-project-sources .amc-note{color:#657484;font-size:13px}
#amc-project-sources p{margin:.5em 0}
#amc-project-sources .amc-review-index{margin:0 0 12px;padding:0}
#amc-project-sources .amc-review-index h2{font-size:1.2rem;margin:.25em 0}
#amc-project-sources .amc-review-groups{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,250px),1fr));gap:8px;align-items:start}
#amc-project-sources .amc-review-group{min-width:0;border:1px solid #dce3e7;border-radius:10px;padding:8px 10px;background:#f8fafb}
#amc-project-sources .amc-review-group>summary{font-size:.95rem;line-height:1.35;padding:4px;overflow-wrap:anywhere}
#amc-project-sources .amc-review-group summary strong{float:right;margin-left:8px}
#amc-project-sources .amc-review-review{border-left:4px solid #b56827}
#amc-project-sources .amc-review-unchanged{border-left:4px solid #3a847d}
#amc-project-sources .amc-review-group ul{margin:.5em 0;padding:0;list-style:none}
#amc-project-sources .amc-review-group li{padding:.4em 0;border-top:1px solid #dce3e7}
#amc-project-sources .amc-review-group li a{font-weight:650;text-decoration:underline;overflow-wrap:anywhere}
#amc-project-sources .amc-review-group li span{display:block;color:#647381;font-size:.83rem;overflow-wrap:anywhere}
#amc-project-sources tr[id]:target{outline:2px solid #3a847d;outline-offset:-2px}

"""


def render_private_document(p):
    return '<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>AMC · Источники проектов</title><style>body{margin:24px;max-width:1440px;background:#fff}'+_CSS+'</style></head><body>'+render_section(p)+'</body></html>'


def attach_private_section(existing, projection):
    """Inert candidate composition for an already-authenticated HTML response.

    Caller owns the current overlay, authentication, private data source and
    exact deployment approval. On a changed template, do not splice at a guess.
    """
    _require(type(existing) is str and existing.count("</head>")==1
             and existing.count("</body>")==1
             and "id=\"amc-project-sources\"" not in existing,
             "unexpected owner HTML envelope")
    fragment=render_section(projection).replace("<details open>","<details>",1)
    existing=existing.replace("</head>","<style>"+_CSS+"</style></head>",1)
    return existing.replace("</body>",fragment+"</body>",1)
