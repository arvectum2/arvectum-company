"""Read established native Company source watch receipts. No scanner, network or authority."""
from pathlib import Path
from datetime import datetime,timedelta,timezone
import fcntl,hashlib,json,os,re,stat,tempfile
from tools.owner_status_watch import load_baseline_bytes
from tools.company_mc_source_watch_summary import sanitize_source_watch_summary
from tools.company_mc_watcher_report_select import MAX_REPORT_BYTES

SCHEMA="company.mc.owner-project-watch/1"
SOURCE="APPROVED_COMPANY_SOURCE_WATCH35"
SIGNALS={
 "changed_source_review_required":"Изменение источника: нужна сверка",
 "observed_source_unchanged":"Проверенный источник без изменений",
 "unscoped_repo_activity_review":"Изменения репозитория вне отслеживаемого пути",
 "incomplete_source_evidence":"Подтверждение источника неполное",
 "existing_os_collector_review_required":"Источник делегирован ОС, здесь не проверялся"}
FNAME="owner-amc-project-watch.json"
LIMIT=262144
REPORT_RE=re.compile(r"company-source-watch-([0-9]{8}T[0-9]{12}Z)\.json")


def require(ok):
    if not ok:raise ValueError("unverified Company source watch")


def digest(b):return hashlib.sha256(b).hexdigest()


def hexpin(x):return type(x) is str and re.fullmatch("[0-9a-f]{64}",x) is not None


def wire(obj):return (json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def unique(pairs):
    out={}
    for k,v in pairs:
        require(k not in out);out[k]=v
    return out


def nonfinite(_):raise ValueError("nonfinite source watch")


def decode(b,limit=LIMIT):
    require(type(b) is bytes and 0<len(b)<=limit)
    return json.loads(b,object_pairs_hook=unique,parse_constant=nonfinite)


def instant(x,now):
    require(type(now) is datetime and now.utcoffset() is not None and type(x) is str and x.endswith(("Z","+00:00")))
    t=datetime.fromisoformat(x);require(t.utcoffset()==timedelta(0) and t<=now);return t


def watch_is_stale(v,now):
    """Daily source observation is historical after the accepted 30h horizon."""
    return v["state"]=="OBSERVED" and now-instant(v["last_observed_at"],now)>timedelta(hours=30)


def validate_watch(v,labels,now):
    require(type(v) is dict and set(v)=={"schema","source","state","last_observed_at","last_report_sha256","scope","projects","actual_acceptance_verified","business_stage_updated","execution_authorized"}
            and v["schema"]==SCHEMA and v["source"]==SOURCE and v["state"] in ("OBSERVED","UNAVAILABLE"))
    require(all(v[k] is False for k in ("actual_acceptance_verified","business_stage_updated","execution_authorized")))
    require(type(labels) is set and len(labels)==23 and "AWM" in labels)
    at=v["last_observed_at"];pin=v["last_report_sha256"]
    if at is None:require(pin is None)
    else:instant(at,now);require(hexpin(pin))
    if v["state"]=="UNAVAILABLE":
        require(v["projects"]==[] and v["scope"] is None);return v
    require(at is not None and v["scope"]=={"projects":22,"source_refs":35,"os_delegated":5})
    rows=v["projects"];require(type(rows) is list and len(rows)==22)
    seen=set()
    for x in rows:
        require(type(x) is dict and set(x)=={"label","signal"} and type(x["label"]) is str and x["label"] not in seen
              and x["signal"] in SIGNALS)
        seen.add(x["label"])
    require(seen==labels-{"AWM"});return v


def projection(report_raw,baseline_raw,filename,labels,now):
    """Require exact approved baseline and exact 35 source identities, not counts alone."""
    baseline=load_baseline_bytes(baseline_raw)
    r=decode(report_raw,MAX_REPORT_BYTES);pin=digest(report_raw)
    summary=sanitize_source_watch_summary(r,pin,now.astimezone(timezone.utc).isoformat())
    at=instant(summary["scanned_at"],now)
    m=REPORT_RE.fullmatch(filename);require(m is not None and m.group(1)==at.strftime("%Y%m%dT%H%M%S%fZ"))
    details=baseline["project_details"];require(set(details)==labels-{"AWM"})
    got={x["project"]:x for x in r["projects"]};require(set(got)==set(details))
    rows=[]
    for label,entry in details.items():
        project=got[label]
        expected={(x["repo"],x["path"],x["scope"],x["ref"]) for x in entry["source_refs"]}
        observed={(x["repo"],x["path"],x["scope"],x["baseline_ref"]) for x in project["observations"]}
        require(expected==observed and len(expected)==len(project["observations"])
                and project["previous_business_stage"]==entry["stage"])
        rows.append({"label":label,"signal":project["review_signal"]})
    out={"schema":SCHEMA,"source":SOURCE,"state":"OBSERVED","last_observed_at":at.isoformat(),
        "last_report_sha256":pin,"scope":{"projects":22,"source_refs":35,"os_delegated":5},
        "projects":sorted(rows,key=lambda x:x["label"].casefold()),"actual_acceptance_verified":False,
        "business_stage_updated":False,"execution_authorized":False}
    return validate_watch(out,labels,now)


def _id(s):return (s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)


def _dir(p):
    p=Path(p);require(p.is_absolute() and p.resolve(strict=True)==p)
    d=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        s=os.fstat(d);require(s.st_uid==os.geteuid() and stat.S_IMODE(s.st_mode)==0o700)
        return p,d,s
    except BaseException:os.close(d);raise


def _leaf(d,ds,name,limit=LIMIT):
    f=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=d)
    try:
        s=os.fstat(f)
        require(stat.S_ISREG(s.st_mode) and s.st_uid==ds.st_uid and s.st_nlink==1 and stat.S_IMODE(s.st_mode)==0o600 and 0<s.st_size<=limit)
        b=bytearray()
        while len(b)<=limit:
            q=os.read(f,min(65536,limit+1-len(b)))
            if not q:break
            b.extend(q)
        require(len(b)==s.st_size and _id(s)==_id(os.fstat(f))==_id(os.stat(name,dir_fd=d,follow_symlinks=False)))
        return bytes(b),s
    finally:os.close(f)


def read_latest(report_directory,baseline_raw,labels,now):
    p,d,s=_dir(report_directory)
    try:
        def newest():
            names=[x for x in os.listdir(d) if REPORT_RE.fullmatch(x)]
            require(bool(names));return max(names)
        selected=newest();b,leaf=_leaf(d,s,selected,MAX_REPORT_BYTES)
        v=projection(b,baseline_raw,selected,labels,now)
        require(selected==newest() and _id(leaf)==_id(os.stat(selected,dir_fd=d,follow_symlinks=False))
             and (p.lstat().st_dev,p.lstat().st_ino)==(s.st_dev,s.st_ino))
        return v
    finally:os.close(d)


def unavailable(previous=None):
    return {"schema":SCHEMA,"source":SOURCE,"state":"UNAVAILABLE",
        "last_observed_at":previous["last_observed_at"] if previous is not None else None,
        "last_report_sha256":previous["last_report_sha256"] if previous is not None else None,
        "scope":None,"projects":[],"actual_acceptance_verified":False,"business_stage_updated":False,"execution_authorized":False}

def publish_project_watch(directory,report_directory,baseline_raw,labels,now):
    """Single owner-local sidecar read, monotonic watermark, explicit unavailable."""
    p,d,ds=_dir(directory)
    try:
        fcntl.flock(d,fcntl.LOCK_EX|fcntl.LOCK_NB)
        path=p/FNAME;before=None;prior=None
        if os.path.lexists(path):
            b,before=_leaf(d,ds,FNAME);prior=validate_watch(decode(b),labels,now)
        try:
            current=read_latest(report_directory,baseline_raw,labels,now)
            if prior is not None and prior["last_observed_at"] is not None:
                a=instant(prior["last_observed_at"],now);b=instant(current["last_observed_at"],now)
                require(b>=a and (b!=a or current["last_report_sha256"]==prior["last_report_sha256"]))
        except (OSError,ValueError,TypeError,KeyError,OverflowError,AttributeError,RecursionError):
            current=unavailable(prior)
        validate_watch(current,labels,now)
        if current==prior:return "UNCHANGED"
        payload=wire(current);require(len(payload)<=LIMIT)
        fd,tmp=tempfile.mkstemp(prefix=".owner-amc-project-watch-",dir=p)
        try:
            with os.fdopen(fd,"wb") as f:f.write(payload);f.flush();os.fsync(f.fileno())
            require((p.lstat().st_dev,p.lstat().st_ino)==(ds.st_dev,ds.st_ino))
            if before is None:
                os.link(tmp,path);os.unlink(tmp)
            else:
                require(_id(path.lstat())==_id(before));os.replace(tmp,path)
            os.fsync(d)
            b,_=_leaf(d,ds,FNAME);require(decode(b)==current)
            return "WRITTEN"
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
    finally:os.close(d)


def watcher_labels(project_projection):
    labels={r["label"] for r in project_projection["rows"]}
    require(len(labels)==len(project_projection["rows"])==23 and "AWM" in labels)
    return labels
