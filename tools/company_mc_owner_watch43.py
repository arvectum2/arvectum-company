"""Read optional paired 43-ref source review; legacy 35 view is independent."""
from datetime import datetime,timedelta,timezone
from tools.company_mc_watcher_report_select import select_latest_watcher_report,MAX_REPORT_BYTES
from tools.company_mc_owner_project_watch import decode,hexpin,instant,SIGNALS
from tools.company_mc_watch_pair import pair_record,wire,sha,PAIR_SCHEMA
from tools.owner_status_watch import load_baseline_bytes
from tools.source_watch_scope_r2 import expanded_baseline,ADDENDUM_SHA256

SCHEMA="company.mc.owner-project-watch-expanded/2"
SCOPE={"projects":22,"legacy_refs":35,"expanded_refs":43,"os_delegated":5}


def req(ok,msg):
    if not ok:raise ValueError(msg)


def validate_snapshot(value,baseline_raw,addendum_raw,now):
    base=load_baseline_bytes(baseline_raw)["project_details"];expanded=expanded_baseline(baseline_raw,addendum_raw)["project_details"]
    req(type(value) is dict and set(value)=={"scanned_at","filename","pair_sha256","legacy_sha256","expanded_sha256","scope","addendum_sha256","projects"}
        and value["scope"]==SCOPE and value["addendum_sha256"]==ADDENDUM_SHA256 and all(hexpin(value[k]) for k in ("pair_sha256","legacy_sha256","expanded_sha256")),"expanded snapshot scope")
    at=instant(value["scanned_at"],now);req(value["filename"]=="company-source-watch-"+at.strftime("%Y%m%dT%H%M%S%fZ")+".json","expanded source date")
    rows=value["projects"];req(type(rows) is list and len(rows)==22,"expanded project coverage")
    seen=set()
    for row in rows:
        req(type(row) is dict and set(row)=={"label","legacy_signal","expanded_signal","added_refs"} and type(row["label"]) is str and row["label"] in base and row["label"] not in seen,"expanded project identity")
        label=row["label"];seen.add(label)
        req(type(row["added_refs"]) is int and row["added_refs"]==len(expanded[label]["source_refs"])-len(base[label]["source_refs"]) and row["legacy_signal"] in SIGNALS and row["expanded_signal"] in SIGNALS,"expanded project signal")
        if not row["added_refs"]:req(row["legacy_signal"]==row["expanded_signal"],"unexpanded project drift")
    req(seen==set(base) and sum(r["added_refs"] for r in rows)==8,"expanded scope drift")
    return value


def read_snapshot(legacy_dir,expanded_dir,pair_dir,baseline_raw,addendum_raw,now):
    """Latest of all three directories must agree: no backtracking over a partial pair."""
    dirs=(legacy_dir,expanded_dir,pair_dir)
    selected=[select_latest_watcher_report(d) for d in dirs]
    legacy,expanded,pair=selected
    req(legacy.filename==expanded.filename==pair.filename,"unpaired newer source report")
    old=decode(legacy.raw_bytes,MAX_REPORT_BYTES);new=decode(expanded.raw_bytes,MAX_REPORT_BYTES);q=decode(pair.raw_bytes,MAX_REPORT_BYTES)
    expected=pair_record(old,new,baseline_raw,addendum_raw,now)
    req(q==expected and pair.raw_bytes==wire(expected) and legacy.sha256==q["legacy_sha256"] and expanded.sha256==q["expanded_sha256"] and legacy.filename==q["filename"],"pair witness mismatch")
    # Avoid reporting a previous pair current while a later partial promotion is
    # racing in another directory. No network, no provider calls.
    again=[select_latest_watcher_report(d) for d in dirs]
    req(all((a.filename,a.sha256)==(b.filename,b.sha256) for a,b in zip(selected,again)),"paired source changed during read")
    base=load_baseline_bytes(baseline_raw)["project_details"];extended=expanded_baseline(baseline_raw,addendum_raw)["project_details"]
    a={x["project"]:x for x in old["projects"]};b={x["project"]:x for x in new["projects"]}
    rows=[{"label":label,"legacy_signal":a[label]["review_signal"],"expanded_signal":b[label]["review_signal"],
           "added_refs":len(extended[label]["source_refs"])-len(base[label]["source_refs"])} for label in sorted(base,key=str.casefold)]
    return validate_snapshot({"scanned_at":q["scanned_at"],"filename":q["filename"],"pair_sha256":pair.sha256,"legacy_sha256":legacy.sha256,
        "expanded_sha256":expanded.sha256,"scope":dict(SCOPE),"addendum_sha256":ADDENDUM_SHA256,"projects":rows},baseline_raw,addendum_raw,now)


def validate_display(v,baseline_raw,addendum_raw,now):
    req(type(v) is dict and set(v)=={"schema","state","last_snapshot","actual_acceptance_verified","business_stage_updated","execution_authorized"}
        and v["schema"]==SCHEMA and v["state"] in ("OBSERVED","UNAVAILABLE") and all(v[k] is False for k in ("actual_acceptance_verified","business_stage_updated","execution_authorized")),"expanded display shape")
    if v["last_snapshot"] is None:req(v["state"]=="UNAVAILABLE","missing expanded observation")
    else:validate_snapshot(v["last_snapshot"],baseline_raw,addendum_raw,now)
    return v


def select_display(legacy_dir,expanded_dir,pair_dir,baseline_raw,addendum_raw,previous,now,*,minimum_observed_at=None):
    """Preserve a prior dated expanded snapshot on failure; never claim a stale/current transition."""
    old=None
    if minimum_observed_at is not None:req(type(minimum_observed_at) is datetime and minimum_observed_at.utcoffset() is not None and minimum_observed_at<=now,"attempt observation floor")
    if previous is not None:old=validate_display(previous,baseline_raw,addendum_raw,now)["last_snapshot"]
    try:
        new=read_snapshot(legacy_dir,expanded_dir,pair_dir,baseline_raw,addendum_raw,now)
        if old is not None:
            a=instant(old["scanned_at"],now);b=instant(new["scanned_at"],now)
            req(b>=a and (b!=a or new==old),"expanded observation regression or rewrite")
        if minimum_observed_at is not None:req(instant(new["scanned_at"],now)>=minimum_observed_at,"no new pair from current producer attempt")
        state="OBSERVED"
    except (ValueError,OSError,TypeError,KeyError,OverflowError,AttributeError,RecursionError):
        new=old;state="UNAVAILABLE"
    return validate_display({"schema":SCHEMA,"state":state,"last_snapshot":new,"actual_acceptance_verified":False,
              "business_stage_updated":False,"execution_authorized":False},baseline_raw,addendum_raw,now)


def display_state(v,now):
    if v["state"]!="OBSERVED":return "UNAVAILABLE"
    return "STALE" if now-instant(v["last_snapshot"]["scanned_at"],now)>timedelta(hours=30) else "OBSERVED"


FILENAME="owner-amc-project-watch-expanded.json"


def publish_display(directory,legacy_dir,expanded_dir,pair_dir,baseline_raw,addendum_raw,now,*,minimum_observed_at=None):
    """Private, independent 43 sidecar with atomic retained watermark; no network."""
    import fcntl,os,tempfile
    from tools.company_mc_owner_project_watch import _dir,_leaf,_id,wire as compact,LIMIT
    p,d,ds=_dir(directory)
    try:
        fcntl.flock(d,fcntl.LOCK_EX|fcntl.LOCK_NB)
        path=p/FILENAME;prior=None;before=None
        if os.path.lexists(path):
            raw,before=_leaf(d,ds,FILENAME);prior=validate_display(decode(raw),baseline_raw,addendum_raw,now)
        current=select_display(legacy_dir,expanded_dir,pair_dir,baseline_raw,addendum_raw,prior,now,minimum_observed_at=minimum_observed_at)
        if current==prior:return "UNCHANGED"
        payload=compact(current);req(0<len(payload)<=LIMIT,"expanded display output bound")
        fd,tmp=tempfile.mkstemp(prefix=".owner-amc-project-watch-expanded-",dir=p)
        try:
            with os.fdopen(fd,"wb") as f:f.write(payload);f.flush();os.fsync(f.fileno())
            req((p.lstat().st_dev,p.lstat().st_ino)==(ds.st_dev,ds.st_ino),"expanded display directory changed")
            if before is None:os.link(tmp,path);os.unlink(tmp)
            else:req(_id(path.lstat())==_id(before),"expanded display predecessor changed");os.replace(tmp,path)
            os.fsync(d)
            raw,_=_leaf(d,ds,FILENAME);req(decode(raw)==current,"expanded display readback")
            return "WRITTEN"
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
    finally:os.close(d)
