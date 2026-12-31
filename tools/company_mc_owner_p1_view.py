"""Existing AMC metadata refresh: read sealed P1 reports, render dates only."""
from datetime import timedelta,timezone
from pathlib import Path
import fcntl,html,os,tempfile
from tools.company_mc_p1_owner_summary import select_latest_summary,SCHEMA as SUMMARY_SCHEMA,MARKS
from tools.company_mc_p1_local_source_read import POLICY_SHA256,EXPECTED,ROUTES
from tools.company_mc_owner_project_watch import _dir,_leaf,_id,decode,wire,LIMIT,instant,hexpin

SCHEMA="company.mc.owner-p1-display/1"
VIEW_POLICY="company.mc.owner-p1-view-policy/1"
FILENAME="owner-amc-p1-summary.json"
STATES={"UNAVAILABLE","DATED_LOCAL_OBSERVATION","HISTORICAL"}
BASIS={"LOCAL_NAMED_BRANCH":"Локальная именованная ветка","CACHED_REMOTE_TRACKING_BRANCH":"Локальная сохранённая remote-tracking ветка","ISOLATED_PINNED_REVIEW":"Изолированный закреплённый объект"}
GROUP_STATES={"OBSERVED","INCOMPLETE","UNAVAILABLE","REF_MOVED_DURING_READ"}
GROUP_KEYS={"basis","state","observed_boards","literal_marker_counts","duplicate_task_ids","unparsed_markers","dated_remote_comparison","remote_current_verified"}
ROW_KEYS={"label","route","expected_unique_task_boards","observed_unique_task_boards","groups","state","actual_acceptance_verified","current_milestone_status"}
SUMMARY_KEYS={"schema","source_report_sha256","source_observed_at_utc","state","projects","expected_unique_task_boards","observed_unique_task_boards","rows","provider_calls","remote_current_verified","actual_acceptance_verified","held_calculator","awm"}
MSK=timezone(timedelta(hours=3))

def req(ok):
    if not ok:raise ValueError("unverified P1 owner display")

def count(n):return type(n) is int and 0<=n<=10**7

def validate_policy(v):
    req(type(v) is dict and set(v)=={"schema","source_policy_sha256","report_directory"} and v["schema"]==VIEW_POLICY and v["source_policy_sha256"]==POLICY_SHA256)
    x=v["report_directory"];req(type(x) is str and 0<len(x)<=4096)
    p=Path(x);req(p.is_absolute() and str(p)==x and ".." not in p.parts)
    req(p.name=="p1-reports" and not any("rehearsal" in y.casefold() for y in p.parts))
    return v

def unavailable(mark=None):
    return {"schema":SCHEMA,"policy_sha256":POLICY_SHA256,"state":"UNAVAILABLE","last_confirmed":mark,"summary":None}

def validate_display(v,now):
    req(type(v) is dict and set(v)=={"schema","policy_sha256","state","last_confirmed","summary"} and v["schema"]==SCHEMA and v["policy_sha256"]==POLICY_SHA256 and v["state"] in STATES)
    mark=v["last_confirmed"]
    if mark is not None:
        req(type(mark) is dict and set(mark)=={"source_observed_at_utc","source_report_sha256"} and hexpin(mark["source_report_sha256"]))
        observed=instant(mark["source_observed_at_utc"],now)
    if v["state"]=="UNAVAILABLE":
        req(v["summary"] is None);return v
    req(mark is not None);s=v["summary"]
    req(type(s) is dict and set(s)==SUMMARY_KEYS and s["schema"]==SUMMARY_SCHEMA and s["state"]==v["state"]
         and all(s[k]==mark[k] for k in mark) and type(s["projects"]) is int and s["projects"]==7 and s["expected_unique_task_boards"]==49
         and type(s["provider_calls"]) is int and s["provider_calls"]==0 and s["remote_current_verified"] is s["actual_acceptance_verified"] is False
         and s["held_calculator"]=={"state":"HELD_REFERENCE_ONLY","no_current_daily_feed":True}
         and s["awm"]=={"state":"SEPARATE_EXISTING_CONTOUR","duplicate_collector":False})
    if v["state"]=="HISTORICAL":req(now-observed>timedelta(hours=30))
    rows=s["rows"];req(type(rows) is list and len(rows)==7);seen=set();total=0
    for row in rows:
        req(type(row) is dict and set(row)==ROW_KEYS and row["label"] in EXPECTED and row["label"] not in seen and row["route"]==ROUTES[row["label"]]
             and row["expected_unique_task_boards"]==EXPECTED[row["label"]] and count(row["observed_unique_task_boards"])
             and row["observed_unique_task_boards"]<=row["expected_unique_task_boards"] and row["state"] in ("OBSERVED","INCOMPLETE")
             and row["actual_acceptance_verified"] is False and row["current_milestone_status"]=="UNKNOWN")
        seen.add(row["label"]);total+=row["observed_unique_task_boards"]
        gs=row["groups"];req(type(gs) is list and 1<=len(gs)<=8);n=0
        for g in gs:
            req(type(g) is dict and set(g)==GROUP_KEYS and g["basis"] in BASIS and g["state"] in GROUP_STATES and count(g["observed_boards"]) and g["remote_current_verified"] is False)
            n+=g["observed_boards"]
            if g["state"]=="OBSERVED":
                c=g["literal_marker_counts"];req(type(c) is dict and set(c)<=MARKS and all(count(x) for x in c.values()) and count(g["duplicate_task_ids"]) and count(g["unparsed_markers"]) and c.get("unknown_duplicate_id",0)==g["duplicate_task_ids"])
            else:req(g["observed_boards"]==0 and g["literal_marker_counts"] is g["duplicate_task_ids"] is g["unparsed_markers"] is None)
            cmp=g["dated_remote_comparison"]
            if cmp is not None:
                req(type(cmp) is dict and set(cmp)=={"state","observed_at_utc"} and cmp["state"] in ("LOCAL_AT_DATED_REMOTE_PIN","LOCAL_DIFFERS_FROM_DATED_REMOTE_PIN"))
                instant(cmp["observed_at_utc"],observed)
        req(n>=row["observed_unique_task_boards"] and (row["state"]=="OBSERVED")==all(g["state"]=="OBSERVED" for g in gs))
    req(seen==set(EXPECTED) and count(s["observed_unique_task_boards"]) and s["observed_unique_task_boards"]==total<=49)
    return v

def publish_summary(directory,policy,source_policy_raw,now):
    """Atomic private view through existing metadata timer; never call producer."""
    validate_policy(policy);p,d,ds=_dir(directory)
    try:
        fcntl.flock(d,fcntl.LOCK_EX|fcntl.LOCK_NB)
        path=p/FILENAME;prior=None;before=None
        if os.path.lexists(path):
            b,before=_leaf(d,ds,FILENAME);prior=validate_display(decode(b),now)
        selected=select_latest_summary(Path(policy["report_directory"]),source_policy_raw,now,prior["last_confirmed"] if prior else None)
        current=validate_display({"schema":SCHEMA,"policy_sha256":POLICY_SHA256,**selected},now)
        if current==prior:return "UNCHANGED"
        raw=wire(current);req(0<len(raw)<=LIMIT)
        fd,tmp=tempfile.mkstemp(prefix=".owner-amc-p1-summary-",dir=p)
        try:
            with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
            req((p.lstat().st_dev,p.lstat().st_ino)==(ds.st_dev,ds.st_ino))
            if before is None:os.link(tmp,path);os.unlink(tmp)
            else:req(_id(path.lstat())==_id(before));os.replace(tmp,path)
            os.fsync(d);result,_=_leaf(d,ds,FILENAME);req(decode(result)==current)
            return "WRITTEN"
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
    finally:os.close(d)

def read_verified_display(value,policy,source_policy_raw,now):
    """Bind published observation to current exact sealed local report after auth."""
    validate_policy(policy);v=validate_display(value,now)
    if v["state"]=="UNAVAILABLE":return v
    prior=v["last_confirmed"]
    selected=select_latest_summary(Path(policy["report_directory"]),source_policy_raw,now,prior)
    if selected["summary"] is None or selected["last_confirmed"]!=prior:return unavailable(prior)
    expected=v["summary"]
    current=selected["summary"]
    if {k:x for k,x in current.items() if k!="state"}!={k:x for k,x in expected.items() if k!="state"}:return unavailable(prior)
    return validate_display({"schema":SCHEMA,"policy_sha256":POLICY_SHA256,**selected},now)

def render_summary(value,now):
    v=validate_display(value,now);state=v["state"];mark=v["last_confirmed"]
    esc=lambda x:html.escape(x,quote=True)
    stamp=lambda x:instant(x,now).astimezone(MSK).strftime("%d.%m.%Y %H:%M МСК")
    out='<section id="amc-p1-local" class="amc-panel"><details><summary>Дополнительные локальные доски · 7 проектов / 49 путей</summary>'
    if state=="UNAVAILABLE":
        text=("Подтверждённый новый локальный отчёт недоступен; последняя дата: "+stamp(mark["source_observed_at_utc"])+"." if mark
              else "Ожидается первый штатный подтверждённый локальный отчёт по 49 доскам.")
        return out+'<p class="amc-muted">'+esc(text)+' Другие 35/43 источника и прежний локальный пилот показаны отдельно.</p></details></section>'
    s=v["summary"];observed=s["source_observed_at_utc"];historic=state=="HISTORICAL" or now-instant(observed,now)>timedelta(hours=30)
    msg=("Последнее историческое локальное наблюдение" if historic else "Последнее датированное локальное наблюдение")+": "+stamp(observed)+". Проверено "+str(s["observed_unique_task_boards"])+" из 49 досок 7 проектов."
    out+='<p>'+esc(msg)+'</p><p class="amc-muted">Чтение локальных Git-объектов, не проверка актуального удалённого main. Отметки задач не подтверждают готовность или приёмку. Исходный 35/43 обход и пилот не складываются с этим объёмом.</p><ul class="amc-p1-list">'
    for row in s["rows"]:
        out+='<li><strong>'+esc(row["label"])+'</strong> · '+str(row["observed_unique_task_boards"])+'/'+str(row["expected_unique_task_boards"])+(' (неполное наблюдение)' if row["state"]!="OBSERVED" else '')+'<br>'
        for g in row["groups"]:
            text=BASIS[g["basis"]]+": "+str(g["observed_boards"])+" проверенных досок"
            if g["state"]!="OBSERVED":text+="; подтверждение неполное"
            else:
                c=g["literal_marker_counts"];text+="; открытых отметок "+str(c.get("open",0))+", отмеченных без приёмки "+str(c.get("checked_unverified",0))
                if g["duplicate_task_ids"] or g["unparsed_markers"]:text+="; есть неоднозначные отметки"
            cmp=g["dated_remote_comparison"]
            if cmp is not None:text+=". "+("Совпала с датированным удалённым ref" if cmp["state"]=="LOCAL_AT_DATED_REMOTE_PIN" else "Отличается от датированного удалённого ref")+" ("+stamp(cmp["observed_at_utc"])+"); актуальный удалённый main не проверен"
            out+='<span>'+esc(text)+'</span>'
        out+='</li>'
    return out+'</ul><p class="amc-muted">Калькулятор закупок — только историческая ссылка, в поток не включён. AWM — отдельный контур.</p></details></section>'

CSS="""
#amc-p1-local summary{font-weight:680;font-size:1.16rem;cursor:pointer;padding:.7em 0}
.amc-p1-list{list-style:none;padding:0;margin:1em 0;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:8px}
.amc-p1-list li{border:1px solid #d9e3e6;border-radius:8px;padding:10px;min-width:0;overflow-wrap:anywhere}
.amc-p1-list li span{display:block;margin:.4em 0;font-size:.88rem}
"""
