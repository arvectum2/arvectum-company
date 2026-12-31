"""One expanded observation, exact legacy compatibility projection, immutable pair witness."""
from collections import Counter
from copy import deepcopy
from datetime import datetime,timezone
import fcntl,hashlib,json,os,stat
from pathlib import Path
from tools.owner_status_watch import load_baseline_bytes,handled_by_collector,safe_save,BASELINE_SHA256
from tools.source_watch_scope_r2 import collect_expanded_review,ADDENDUM_SHA256
from tools.company_mc_expanded_watch_review import sanitize_expanded_watch_review
from tools.company_mc_source_watch_summary import sanitize_source_watch_summary,_signal

PAIR_SCHEMA="company.mc.source-watch-pair/1"
LEGACY_SCHEMA="arvectum.company.project-source-watch-report/1"


def req(ok,msg):
    if not ok:raise ValueError(msg)


def wire(v):return json.dumps(v,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False).encode()+b"\n"


def sha(v):return hashlib.sha256(v).hexdigest()


def _identity(r,flag):return (r["repo"],r["path"],r["scope"],r["baseline_ref" if flag else "ref"])


def legacy_from_expanded(expanded,baseline_raw,addendum_raw,now):
    """Subset the same scan, not a second network collection or revised baseline."""
    req(type(now) is datetime and now.utcoffset() is not None,"explicit clock")
    sanitize_expanded_watch_review(expanded,sha(wire(expanded)),now.astimezone(timezone.utc).isoformat(),baseline_raw=baseline_raw,addendum_raw=addendum_raw)
    base=load_baseline_bytes(baseline_raw);original=base["project_details"]
    out=deepcopy(expanded);out.pop("scope_addendum_sha256");out.pop("scope_state");out["schema"]=LEGACY_SCHEMA
    seen={p["project"]:p for p in out["projects"]};req(set(seen)==set(original),"legacy project identities")
    projects=[]
    for label,entry in original.items():
        p=seen[label];observed={_identity(x,True):x for x in p["observations"]}
        refs=[_identity(x,False) for x in entry["source_refs"]]
        req(all(x in observed for x in refs) and len(refs)==len(set(refs)),"missing original observation")
        o=[observed[x] for x in refs];p["observations"]=o;p["review_signal"]=_signal({x["state"] for x in o})
        projects.append(p)
    out["projects"]=projects
    refs=[x for p in original.values() for x in p["source_refs"]];delegated=sum(map(handled_by_collector,refs))
    out["coverage"].update(source_refs=len(refs),additional_refs=len(refs)-delegated,
        review_signals=dict(Counter(p["review_signal"] for p in projects)))
    req(len(refs)==35 and delegated==5,"legacy fixed scope")
    sanitize_source_watch_summary(out,sha(wire(out)),now.astimezone(timezone.utc).isoformat())
    return out


def collect_pair(baseline_raw,addendum_raw,fetch,*,now):
    """Exactly one expanded collector call; old report generated from its observations."""
    expanded=collect_expanded_review(baseline_raw,addendum_raw,fetch,now=now)
    return legacy_from_expanded(expanded,baseline_raw,addendum_raw,now),expanded


def pair_record(legacy,expanded,baseline_raw,addendum_raw,now):
    expected=legacy_from_expanded(expanded,baseline_raw,addendum_raw,now)
    req(wire(expected)==wire(legacy),"legacy not exact subset of paired expanded observation")
    at=datetime.fromisoformat(expanded["scanned_at"]);req(at.utcoffset()==timezone.utc.utcoffset(None),"pair UTC")
    return {"schema":PAIR_SCHEMA,"scanned_at":expanded["scanned_at"],
            "filename":"company-source-watch-"+at.strftime("%Y%m%dT%H%M%S%fZ")+".json",
            "legacy_sha256":sha(wire(legacy)),"expanded_sha256":sha(wire(expanded)),
            "baseline_sha256":BASELINE_SHA256,"addendum_sha256":ADDENDUM_SHA256,
            "scope":{"projects":22,"legacy_refs":35,"expanded_refs":43,"os_delegated":5},
            "single_observation":True,"actual_acceptance_verified":False,"business_stage_updated":False,"execution_authorized":False}


def _directory(path):
    p=Path(path);req(p.is_absolute() and p.resolve(strict=True)==p,"exact private output directory")
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        s=os.fstat(fd);req(s.st_uid==os.geteuid() and stat.S_IMODE(s.st_mode)==0o700,"owner-private output")
    except BaseException:os.close(fd);raise
    return p,fd,s


def publish_pair(legacy_dir,expanded_dir,pair_dir,legacy,expanded,baseline_raw,addendum_raw,now):
    """Append legacy first, expanded second, witness last; never overwrite history.

    A crash may leave an unpaired dated report. The expanded consumer requires
    all three *latest* receipts and never claims an old pair as new. Legacy
    pilot keeps its true 35-source report contract even if pair publication fails.
    """
    record=pair_record(legacy,expanded,baseline_raw,addendum_raw,now);dirs=[]
    try:
        for p in (legacy_dir,expanded_dir,pair_dir):dirs.append(_directory(p))
        req(len({(s.st_dev,s.st_ino) for _,_,s in dirs})==3,"distinct report directories")
        fcntl.flock(dirs[2][1],fcntl.LOCK_EX|fcntl.LOCK_NB)
        name=record["filename"];md=name[:-5]+".md"
        for i,(p,fd,s) in enumerate(dirs):
            req(not any(os.path.lexists(p/n) for n in ((name,md) if i<2 else (name,))),"immutable pair destination exists")
            req((p.lstat().st_dev,p.lstat().st_ino)==(s.st_dev,s.st_ino),"output directory changed")
        lp,_=safe_save(dirs[0][0],legacy);ep,_=safe_save(dirs[1][0],expanded)
        req(lp.name==ep.name==name and sha(lp.read_bytes())==record["legacy_sha256"] and sha(ep.read_bytes())==record["expanded_sha256"],"pair report readback")
        p,fd,s=dirs[2];req((p.lstat().st_dev,p.lstat().st_ino)==(s.st_dev,s.st_ino),"pair directory changed")
        w=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=fd)
        with os.fdopen(w,"wb") as f:f.write(wire(record));f.flush();os.fsync(f.fileno())
        os.fsync(fd)
        return record
    finally:
        for _,fd,_ in reversed(dirs):os.close(fd)
