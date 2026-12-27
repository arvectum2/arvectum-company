"""Owner-local pilot sidecar: retain last accepted dated projection, never rewind."""
from datetime import datetime,timedelta,timezone
from pathlib import Path
import fcntl,os,tempfile
from tools.company_mc_owner_project_watch import _dir,_leaf,_id,decode,wire,require,instant,hexpin,LIMIT
from tools.company_mc_owner_pilot_detail import (
    read_pinned_pilot_run,select_latest_pilot_run,refresh_local_projection,validate_local_projection_envelope,
)
from tools.company_mc_owner_sources_view import _decode

FILE="owner-amc-project-current.json"
SCHEMA="company.mc.owner-project-current/1"
POLICY_SCHEMA="company.mc.owner-project-pilot-policy/1"


def check_policy(p,now):
    require(type(p) is dict and set(p)=={"schema","prior_run_name","prior_receipt_pin","prior_report_pin",
           "prior_watch_sha256","prior_watch_scanned_at","expected_inputs"} and p["schema"]==POLICY_SCHEMA)
    require(type(p["prior_run_name"]) is str and all(hexpin(p[k]) for k in ("prior_receipt_pin","prior_report_pin","prior_watch_sha256")))
    instant(p["prior_watch_scanned_at"],now)
    require(type(p["expected_inputs"]) is dict and set(p["expected_inputs"])=={"inventory","base_report","config"}
            and all(hexpin(v) for v in p["expected_inputs"].values()))
    return p


def validate_current(v,baseline_raw,baseline_pin,policy,now):
    """Current status separately from dated fallback, even after freshness expires."""
    p=check_policy(policy,now);old=_decode(baseline_raw,baseline_pin)
    require(type(v) is dict and set(v)=={"schema","state","last_pilot"} and v["schema"]==SCHEMA
            and v["state"] in ("OBSERVED","UNAVAILABLE"))
    q=v["last_pilot"]
    if q is None:
        require(v["state"]=="UNAVAILABLE");return old,{"state":"UNAVAILABLE","source_prepared_at":None}
    require(type(q) is dict)
    prepared=instant(q["source_prepared_at"],now)
    stale=now-prepared>timedelta(hours=30)
    # Explicitly historical structural validation once the actual receipt is stale.
    # The display state remains STALE/UNAVAILABLE and no timestamp is rewritten.
    assessed=min(now,prepared+timedelta(hours=30))
    projection=validate_local_projection_envelope(q,baseline_projection_raw=baseline_raw,baseline_pin=baseline_pin,
        prior_receipt_pin=p["prior_receipt_pin"],prior_report_pin=p["prior_report_pin"],
        prior_watch_sha256=p["prior_watch_sha256"],prior_watch_scanned_at=p["prior_watch_scanned_at"],now=assessed)
    state="UNAVAILABLE" if v["state"]=="UNAVAILABLE" else "STALE" if stale else "OBSERVED"
    return projection,{"state":state,"source_prepared_at":prepared.isoformat()}


def _advances(previous,current,now):
    if previous is None:return
    a=instant(previous["source_prepared_at"],now);b=instant(current["source_prepared_at"],now)
    require(b>=a and (b!=a or previous==current))
    a=instant(previous["source_watch_scanned_at"],now);b=instant(current["source_watch_scanned_at"],now)
    require(b>=a and ((b==a)==(previous["source_watch_sha256"]==current["source_watch_sha256"])))
    old={r["label"]:r["local_pilot"] for r in previous["projection"]["rows"]}
    new={r["label"]:r["local_pilot"] for r in current["projection"]["rows"]}
    require(set(old)==set(new))
    for label,x in old.items():
        y=new[label]
        if x is None:require(y is None);continue
        require(y is not None and x["boards"]==y["boards"])
        amax=instant(x["at"],now);bmax=instant(y["at"],now)
        amin=instant(x["first_at"],amax);bmin=instant(y["first_at"],bmax)
        require(bmax>=amax and bmin>=amin and (bmax!=amax or x==y))


def unavailable(previous=None):
    return {"schema":SCHEMA,"state":"UNAVAILABLE","last_pilot":None if previous is None else previous["last_pilot"]}


def publish_current(directory,pilot_directory,baseline_raw,baseline_pin,policy,now):
    p=check_policy(policy,now)
    h,d,ds=_dir(directory)
    try:
        fcntl.flock(d,fcntl.LOCK_EX|fcntl.LOCK_NB)
        path=h/FILE;prior=None;before=None
        if os.path.lexists(path):
            raw,before=_leaf(d,ds,FILE);prior=decode(raw);validate_current(prior,baseline_raw,baseline_pin,p,now)
        try:
            old=read_pinned_pilot_run(pilot_directory,p["prior_run_name"],p["prior_receipt_pin"],p["expected_inputs"],now)
            latest=select_latest_pilot_run(pilot_directory,p["expected_inputs"],now)
            q=refresh_local_projection(projection_raw=baseline_raw,projection_pin=baseline_pin,prior_run=old,
                  prior_receipt_pin=p["prior_receipt_pin"],latest_run=latest,expected_inputs=p["expected_inputs"],now=now)
            _advances(None if prior is None else prior["last_pilot"],q,now)
            current={"schema":SCHEMA,"state":"OBSERVED","last_pilot":q}
            validate_current(current,baseline_raw,baseline_pin,p,now)
        except (OSError,ValueError,TypeError,KeyError,OverflowError,AttributeError,RecursionError):
            current=unavailable(prior)
        if current==prior:return "UNCHANGED"
        b=wire(current);require(0<len(b)<=LIMIT)
        fd,tmp=tempfile.mkstemp(prefix=".owner-amc-project-current-",dir=h)
        try:
            with os.fdopen(fd,"wb") as f:f.write(b);f.flush();os.fsync(f.fileno())
            require((h.lstat().st_dev,h.lstat().st_ino)==(ds.st_dev,ds.st_ino))
            if before is None:os.link(tmp,path);os.unlink(tmp)
            else:require(_id(path.lstat())==_id(before));os.replace(tmp,path)
            os.fsync(d)
            raw,_=_leaf(d,ds,FILE);require(decode(raw)==current)
            return "WRITTEN"
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
    finally:os.close(d)
