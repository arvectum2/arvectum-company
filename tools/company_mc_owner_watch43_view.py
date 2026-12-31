"""Optional source-only expanded43 view; original 35 observation stays independent."""
from datetime import datetime,timedelta,timezone
from pathlib import Path
import html,os
from tools.owner_status_watch import BASELINE_SHA256
from tools.source_watch_scope_r2 import ADDENDUM_SHA256
from tools.company_mc_owner_project_watch import _dir,_leaf,decode,instant,SIGNALS
from tools.company_mc_owner_watch43 import validate_display,read_snapshot,display_state,FILENAME,req
from tools.company_mc_watcher_report_select import MAX_REPORT_BYTES
from tools.company_mc_watch_pair import pair_record,wire,sha

POLICY_SCHEMA="company.mc.owner-watch43-view-policy/1"
KEYS={"schema","source_root","legacy_directory","baseline_sha256","addendum_sha256"}
MSK=timezone(timedelta(hours=3))

def _path(s):
    req(type(s) is str and 0<len(s)<=4096,"fixed source directory")
    p=Path(s);req(p.is_absolute() and str(p)==s and ".." not in p.parts,"fixed source directory");return p

def validate_policy(p):
    req(type(p) is dict and set(p)==KEYS and p["schema"]==POLICY_SCHEMA
        and p["baseline_sha256"]==BASELINE_SHA256 and p["addendum_sha256"]==ADDENDUM_SHA256,"expanded source policy pins")
    root,legacy=_path(p["source_root"]),_path(p["legacy_directory"])
    req(root!=legacy and root not in legacy.parents and legacy not in root.parents,"separate producer paths")
    return p

def unavailable(at=None):
    return {"state":"UNAVAILABLE","scanned_at":at,"rows":[]}

def _sidecar(path):
    p,d,ds=_dir(path)
    try:
        raw,_=_leaf(d,ds,FILENAME);return raw
    finally:os.close(d)

def _retained_date(snap,legacy,root,baseline_raw,addendum_raw,now):
    """Only label a historical date confirmed if its exact old receipt survives."""
    if snap is None:return None
    name=snap["filename"];parts=[]
    try:
        for directory in (legacy,root/"expanded-reports",root/"pair-receipts"):
            p,d,ds=_dir(directory)
            try:raw,_=_leaf(d,ds,name,MAX_REPORT_BYTES);parts.append(raw)
            finally:os.close(d)
        expected=pair_record(decode(parts[0],MAX_REPORT_BYTES),decode(parts[1],MAX_REPORT_BYTES),baseline_raw,addendum_raw,now)
        req(parts[2]==wire(expected) and expected["filename"]==name and expected["scanned_at"]==snap["scanned_at"]
            and sha(parts[0])==expected["legacy_sha256"]==snap["legacy_sha256"]
            and sha(parts[1])==expected["expanded_sha256"]==snap["expanded_sha256"]
            and sha(parts[2])==snap["pair_sha256"],"retained pair identity")
        return expected["scanned_at"]
    except (ValueError,OSError,TypeError,KeyError,OverflowError,AttributeError,RecursionError):
        return None

def read_expanded_view(policy,baseline_raw,addendum_raw,now):
    """Read only the existing producer's typed result; no transport or writing.

    A genuine current display must match the latest sealed pair AND the
    publisher's current attempt-aware sidecar. A missing or failed producer
    never re-promotes an older pair. Historical fallback exposes date only.
    """
    p=validate_policy(policy);root=_path(p["source_root"]);legacy=_path(p["legacy_directory"])
    # Validate exact static source bytes even when there is no first pair yet.
    from tools.source_watch_scope_r2 import expanded_baseline
    expanded_baseline(baseline_raw,addendum_raw)
    side=root/"consumer-preview";old=None;snap=None
    try:
        raw=_sidecar(side)
        v=validate_display(decode(raw),baseline_raw,addendum_raw,now)
        snap=v["last_snapshot"]
        if v["state"]!="OBSERVED":return unavailable(_retained_date(snap,legacy,root,baseline_raw,addendum_raw,now))
        actual=read_snapshot(legacy,root/"expanded-reports",root/"pair-receipts",baseline_raw,addendum_raw,now)
        req(actual==snap and _sidecar(side)==raw,"expanded producer observation changed")
        old=actual["scanned_at"];state=display_state(v,now)
        rows=[x for x in snap["projects"] if x["added_refs"]>0] if state=="OBSERVED" else []
        return {"state":state,"scanned_at":old,"rows":rows}
    except (ValueError,OSError,TypeError,KeyError,OverflowError,AttributeError,RecursionError):
        return unavailable(_retained_date(snap,legacy,root,baseline_raw,addendum_raw,now))

def render_expanded_view(v,now):
    req(type(v) is dict and set(v)=={"state","scanned_at","rows"} and v["state"] in ("OBSERVED","STALE","UNAVAILABLE")
         and type(v["rows"]) is list,"expanded view shape")
    at=v["scanned_at"];state=v["state"]
    if at is not None:t=instant(at,now)
    else:req(state=="UNAVAILABLE","no expanded observation")
    esc=lambda s:html.escape(s,quote=True)
    stamp=t.astimezone(MSK).strftime("%d.%m.%Y %H:%M МСК") if at is not None else None
    out='<section id="amc-watch43" class="amc-panel"><details><summary>Расширенная сверка источников · 43</summary>'
    out+='<p>Дополнительно к исходному охвату 35 источников: 8 новых источников по 7 проектам. Это не новая отдельная проверка и не статус выполнения задач.</p>'
    if state!="OBSERVED":
        req(v["rows"]==[],"no current expanded rows")
        if state=="STALE":
            req(now-t>timedelta(hours=30),"expanded stale clock")
            msg="Расширенное наблюдение устарело. Последняя дата: "+stamp+"."
        else:msg=("Расширенная сверка не подтверждена. Последняя подтверждённая дата: "+stamp+"." if stamp
                  else "Ожидается первый подтверждённый штатный результат расширенной сверки.")
        return out+'<p class="amc-muted">'+esc(msg)+' Исходные 35 источников отображаются отдельно.</p></details></section>'
    req(now-t<=timedelta(hours=30) and len(v["rows"])==7,"expanded current scope")
    rows=[];names=set();n=0
    for r in v["rows"]:
        req(type(r) is dict and set(r)=={"label","legacy_signal","expanded_signal","added_refs"}
            and type(r["label"]) is str and r["label"].isprintable() and 0<len(r["label"])<=150 and r["label"] not in names
            and type(r["added_refs"]) is int and r["added_refs"]>0 and r["legacy_signal"] in SIGNALS and r["expanded_signal"] in SIGNALS,"expanded row")
        names.add(r["label"]);n+=r["added_refs"]
        rows.append('<li><strong>'+esc(r["label"])+'</strong> · +'+str(r["added_refs"])+'<br>Исходный охват: '+esc(SIGNALS[r["legacy_signal"]])+'<br>Расширенный охват: '+esc(SIGNALS[r["expanded_signal"]])+'</li>')
    req(n==8,"expanded additional count")
    return out+'<p>Последнее парное наблюдение: '+esc(stamp)+'. 22 проекта / 43 источника; 5 делегированы. Сравнение только расширенных семи проектов:</p><ul class="amc-watch43-list">'+''.join(rows)+'</ul></details></section>'
