"""Proposed P1 native Git object-only reader, separate from existing 35/43 reports."""
from datetime import datetime,timedelta,timezone
from pathlib import Path,PurePosixPath
import hashlib,json,os,re,stat,subprocess
from tools.native_spec_inventory import task_marker_observations

POLICY_SHA256="04d47e707b5e5f36a3ce6d8db56f48f2f25b4772dba7e9b97ed1a45a3b934fd2"
REGISTRY_SHA256="637cdd37d91e46cd4e1e024d7890829323c1c9fd59e320830adfdfef20ee0f34"
POLICY_SCHEMA="company.mc.P1-private-local-read-scope-proposal/1"
REPORT_SCHEMA="company.mc.p1-local-source-observation/1"
EXPECTED={"Arvectum Skills":28,"Infrastructure":3,"ARC":13,"Arvectum Company":2,"Балтика":1,"1С Lab":1,"Brand Identity":1}
ROUTES={"Arvectum Skills":"AUTHORIZED_PRIVATE_READ","Infrastructure":"AUTHORIZED_PRIVATE_READ","ARC":"AUTHORIZED_PRIVATE_READ","Arvectum Company":"LOCAL_GIT_READ","Балтика":"LOCAL_GIT_READ","1С Lab":"LOCAL_GIT_READ","Brand Identity":"DESIGN_BRANCH_READ"}
MAX_BLOB=4*1024*1024


def req(ok,msg):
    if not ok:raise ValueError(msg)


def sha(b):return hashlib.sha256(b).hexdigest()


def wire(v):return (json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def _unique(pairs):
    out={}
    for k,v in pairs:req(k not in out,"duplicate policy field");out[k]=v
    return out


def _nonfinite(_):raise ValueError("nonfinite policy")


def _hex(s,n):return type(s) is str and re.fullmatch(f"[a-f0-9]{{{n}}}",s) is not None


def _rel(s):return type(s) is str and 0<len(s)<=4096 and not PurePosixPath(s).is_absolute() and "\\" not in s and not any(c in s for c in ("\x00","\r","\n")) and all(p not in ("",".","..") for p in s.split("/"))


def _clock(t,now):
    req(type(t) is str and t.endswith(("Z","+00:00")) and type(now) is datetime and now.utcoffset() is not None,"explicit UTC time")
    v=datetime.fromisoformat(t);req(v.utcoffset()==timedelta(0) and v<=now,"future source time");return v


def load_policy(raw,now):
    """Only exact reviewed private policy is addressable. No generic path inputs."""
    req(type(raw) is bytes and 0<len(raw)<=1024*1024 and sha(raw)==POLICY_SHA256,"unbound P1 policy")
    p=json.loads(raw,object_pairs_hook=_unique,parse_constant=_nonfinite)
    req(p["schema"]==POLICY_SCHEMA and p["source_registry_sha256"]==REGISTRY_SHA256 and p["status"]=="OWNER_ADMISSION_REQUIRED_NO_LIVE_CHANGE" and p["actual_acceptance_verified"] is p["execution_authorized"] is p["new_scanner_authorized"] is p["new_credentials_required"] is False and p["existing_35_43_output_unchanged"] is p["same_existing_cadence_proposed"] is True,"P1 scope flags")
    _clock(p["created_at_utc"],now);_clock(p["source_observed_at_utc"],now)
    lanes=p["lanes"];req(type(lanes) is list and len(lanes)==7,"P1 seven lanes")
    labels=set()
    for lane in lanes:
        label=lane["label"];req(label in EXPECTED and label not in labels and lane["route"]==ROUTES[label] and lane["unique_task_board_paths"]==EXPECTED[label] and lane["source_status_only"] is lane["owner_admission_required"] is True and lane["actual_acceptance_verified"] is False,"P1 lane identity");labels.add(label)
        boards=set()
        for g in lane["native_groups"]:
            ref=g["ref"];loc=g["location"];req(type(loc) is str and Path(loc).is_absolute() and str(Path(loc))==loc and ".." not in Path(loc).parts and _hex(g["observed_revision"],40),"native lane identity")
            req(ref=="HEAD" or type(ref) is str and re.fullmatch(r"refs/(?:heads|remotes/origin)/[A-Za-z0-9_.\-/]+",ref) and ".." not in ref,"native ref scope")
            paths=g["paths"];req(type(paths) is list and len(paths)==len(set(paths)) and all(_rel(x) for x in paths),"fixed source paths")
            evidence=g["identity_evidence"];req(type(evidence) is list and {x["path"] for x in evidence}==set(paths) and len(evidence)==len(paths),"source path evidence")
            req(all(_hex(x["blob_oid"],40) and _hex(x["raw_sha256"],64) for x in evidence),"pinned original local object")
            boards.update(x for x in paths if x.endswith('/tasks.md'))
        req(len(boards)==EXPECTED[label],"P1 board count")
    req(labels==set(EXPECTED) and p["summary"]["unique_project_board_paths"]==49 and p["held_calculator"]=={"state":"HELD_REFERENCE_ONLY","no_current_daily_feed":True} and p["awm"]=={"state":"SEPARATE_EXISTING_CONTOUR","duplicate_collector":False},"P1 excluded scopes")
    return p


class LocalGit:
    """Fixed built-ins with protocols disabled; no fetch, shell or working-tree read."""
    def __init__(self,location):
        p=Path(location);s=p.lstat();req(p.resolve(strict=True)==p and stat.S_ISDIR(s.st_mode) and s.st_uid==os.geteuid() and not s.st_mode&0o022,"owner Git location")
        self.root=p
        out=self._git('rev-parse','--show-toplevel');req(out is not None and out.decode().strip()==str(p),"exact local repository")
    def _git(self,*args,cap=MAX_BLOB):
        command=['/usr/bin/git','--no-replace-objects','-c','credential.helper=','-c','core.hooksPath=/dev/null','-c','protocol.allow=never','-c','protocol.https.allow=never','-c','protocol.ssh.allow=never','-C',str(self.root),*args]
        env={'PATH':'/usr/bin:/bin','HOME':str(Path.home()),'GIT_CONFIG_NOSYSTEM':'1','GIT_CONFIG_GLOBAL':'/dev/null','GIT_TERMINAL_PROMPT':'0','GIT_NO_LAZY_FETCH':'1','GIT_ASKPASS':'/usr/bin/false','GIT_SSH_COMMAND':'/usr/bin/false','LC_ALL':'C'}
        try:p=subprocess.run(command,stdin=subprocess.DEVNULL,capture_output=True,timeout=8,env=env)
        except (OSError,subprocess.TimeoutExpired):return None
        if p.returncode or len(p.stdout)>cap:return None
        return p.stdout
    def revision(self,ref):
        raw=self._git('rev-parse','--verify',ref+'^{commit}',cap=128)
        v=raw.decode().strip() if raw is not None else None
        return v if _hex(v,40) else None
    def blob(self,revision,path):
        req(_hex(revision,40) and _rel(path),"fixed local object identity")
        oid=self._git('rev-parse','--verify',revision+':'+path,cap=128)
        oid=oid.decode().strip() if oid is not None else None
        if not _hex(oid,40):return None
        size=self._git('cat-file','-s',oid,cap=128)
        if size is None or not size.strip().isdigit() or int(size)>MAX_BLOB:return None
        raw=self._git('cat-file','blob',oid)
        if raw is None or len(raw)!=int(size) or hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()!=oid:return None
        return oid,raw


def _observe_group(lane,group,reader_factory):
    pinned=group["observed_revision"];ref=group["ref"]
    basis=("ISOLATED_PINNED_REVIEW" if ref=="HEAD" else "CACHED_REMOTE_TRACKING_BRANCH" if ref.startswith("refs/remotes/") else "LOCAL_NAMED_BRANCH")
    out={"basis":basis,"ref":ref,"policy_revision":pinned,"observed_revision":None,"checked_ref_revision":None,"state":"UNAVAILABLE","sources":[],"remote_current_verified":False}
    try:
        reader=reader_factory(group["location"])
        start=reader.revision(ref)
        revision=pinned if ref=="HEAD" else start
        out["checked_ref_revision"]=start
        if not _hex(revision,40):return out
        out["observed_revision"]=revision
        remote=lane["observed_remote_identity"]
        if _hex(remote.get("head"),40):
            out["dated_remote_comparison"]={"state":"LOCAL_AT_DATED_REMOTE_PIN" if revision==remote["head"] else "LOCAL_DIFFERS_FROM_DATED_REMOTE_PIN","observed_at_utc":remote["observed_at_utc"]}
        for path in group["paths"]:
            row={"path":path,"state":"UNAVAILABLE","task_board":path.endswith("/tasks.md"),"actual_acceptance_verified":False}
            out["sources"].append(row)
            blob=reader.blob(revision,path)
            if blob is None:continue
            oid,raw=blob
            req(type(raw) is bytes and len(raw)<=MAX_BLOB and _hex(oid,40) and hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==oid,"Git object identity")
            row.update(blob_oid=oid,raw_sha256=sha(raw),bytes=len(raw))
            if row["task_board"]:
                try:
                    markers=task_marker_observations(raw.decode("utf-8"))
                    row.update(task_counts=markers["task_counts"],duplicate_task_ids=len(markers["duplicate_ids"]),unparsed_markers=len(markers["unparsed_markers"]))
                except (UnicodeError,ValueError):continue
            row["state"]="OBSERVED"
        finish=reader.revision(ref)
        if ref!="HEAD" and finish!=start:
            out["state"]="REF_MOVED_DURING_READ"
            for row in out["sources"]:row["state"]="UNAVAILABLE"
        else:
            out["state"]="OBSERVED" if all(r["state"]=="OBSERVED" for r in out["sources"]) else "INCOMPLETE"
    except (OSError,ValueError,UnicodeError):
        out["state"]="UNAVAILABLE"
        for row in out["sources"]:row["state"]="UNAVAILABLE"
    return out


def read_p1_observation(policy_raw,now,reader_factory=LocalGit):
    policy=load_policy(policy_raw,now)
    lanes=[]
    for lane in policy["lanes"]:
        groups=[_observe_group(lane,g,reader_factory) for g in lane["native_groups"]]
        observed={row["path"] for g in groups if g["state"]=="OBSERVED" for row in g["sources"] if row["task_board"] and row["state"]=="OBSERVED"}
        lanes.append({"label":lane["label"],"route":lane["route"],"expected_unique_task_boards":lane["unique_task_board_paths"],"observed_unique_task_boards":len(observed),
                      "groups":groups,"state":"OBSERVED" if all(g["state"]=="OBSERVED" for g in groups) else "INCOMPLETE","actual_acceptance_verified":False,"current_milestone_status":"UNKNOWN","remote_current_verified":False})
    return {"schema":REPORT_SCHEMA,"policy_sha256":POLICY_SHA256,"observed_at_utc":now.astimezone(timezone.utc).isoformat(),"lanes":lanes,
            "expected_unique_task_boards":49,"observed_unique_task_boards":sum(x["observed_unique_task_boards"] for x in lanes),
            "actual_acceptance_verified":False,"remote_current_verified":False,"existing_35_43_output_changed":False,"provider_calls":0,
            "held_calculator":policy["held_calculator"],"awm":policy["awm"]}


def publish_report(report,out_dir):
    root=Path(out_dir); s=root.lstat()
    req(root.resolve(strict=True)==root and stat.S_ISDIR(s.st_mode) and s.st_uid==os.geteuid() and stat.S_IMODE(s.st_mode)==0o700,"private output directory")
    req(report["schema"]==REPORT_SCHEMA and report["policy_sha256"]==POLICY_SHA256 and report["provider_calls"]==0,"P1 report identity")
    stamp=datetime.fromisoformat(report["observed_at_utc"]).astimezone(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    name=root/("company-p1-local-source-"+stamp+".json")
    raw=wire(report)
    with os.fdopen(os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),"wb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    return name


def main():
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy",required=True,type=Path)
    parser.add_argument("--out-dir",required=True,type=Path)
    args=parser.parse_args()
    p=args.policy;s=p.lstat()
    req(p.resolve(strict=True)==p and stat.S_ISREG(s.st_mode) and s.st_uid==os.geteuid() and stat.S_IMODE(s.st_mode)==0o600 and s.st_nlink==1 and s.st_size<=1024*1024,"private policy custody")
    report=read_p1_observation(p.read_bytes(),datetime.now(timezone.utc))
    name=publish_report(report,args.out_dir)
    print(json.dumps({"report":str(name),"sha256":sha(name.read_bytes()),"observed_unique_task_boards":report["observed_unique_task_boards"],"expected_unique_task_boards":49,"lane_states":{x["label"]:x["state"] for x in report["lanes"]},"provider_calls":0},ensure_ascii=False))
    return 0 if report["observed_unique_task_boards"]==49 and all(x["state"]=="OBSERVED" for x in report["lanes"]) else 2


if __name__=="__main__":raise SystemExit(main())
