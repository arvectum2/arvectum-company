"""Owner metadata only; safe display of a dated P1 local Git observation."""
from datetime import timedelta
import json
from tools.company_mc_p1_local_source_read import (
    POLICY_SHA256,REPORT_SCHEMA,EXPECTED,ROUTES,sha,req,_clock,_hex,
    _nonfinite,_unique,load_policy,
)

SCHEMA="company.mc.owner-p1-local-source-summary/1"
ROOT={"schema","policy_sha256","observed_at_utc","lanes","expected_unique_task_boards","observed_unique_task_boards","actual_acceptance_verified","remote_current_verified","existing_35_43_output_changed","provider_calls","held_calculator","awm"}
LANE={"label","route","expected_unique_task_boards","observed_unique_task_boards","groups","state","actual_acceptance_verified","current_milestone_status","remote_current_verified"}
GROUP={"basis","ref","policy_revision","observed_revision","checked_ref_revision","state","sources","remote_current_verified"}
ROW={"path","state","task_board","actual_acceptance_verified"}
MARKS={"open","checked_unverified","unknown_duplicate_id","unknown_marker"}
def _count(n):return type(n) is int and 0<=n<=10**7

def project_p1_report(raw,expected_sha,policy_raw,now):
    policy=load_policy(policy_raw,now)
    req(type(raw) is bytes and 0<len(raw)<=1024*1024 and _hex(expected_sha,64) and sha(raw)==expected_sha,"P1 report pin")
    p=json.loads(raw,object_pairs_hook=_unique,parse_constant=_nonfinite)
    req(set(p)==ROOT and p["schema"]==REPORT_SCHEMA and p["policy_sha256"]==POLICY_SHA256 and p["actual_acceptance_verified"] is p["remote_current_verified"] is p["existing_35_43_output_changed"] is False and type(p["provider_calls"]) is int and p["provider_calls"]==0 and p["expected_unique_task_boards"]==49 and p["held_calculator"]==policy["held_calculator"] and p["awm"]==policy["awm"],"P1 report scope")
    stamp=_clock(p["observed_at_utc"],now)
    expected={l["label"]:l for l in policy["lanes"]}
    req(type(p["lanes"]) is list and len(p["lanes"])==7,"P1 lane count")
    seen=set();out=[]
    for l in p["lanes"]:
        label=l["label"];req(set(l)==LANE and label in expected and label not in seen and l["route"]==ROUTES[label] and l["expected_unique_task_boards"]==EXPECTED[label] and l["state"] in ("OBSERVED","INCOMPLETE") and l["actual_acceptance_verified"] is l["remote_current_verified"] is False and l["current_milestone_status"]=="UNKNOWN","P1 lane scope");seen.add(label)
        fixed=expected[label];req(type(l["groups"]) is list and len(l["groups"])==len(fixed["native_groups"]),"P1 group cardinality")
        groups=[];observed=set()
        for g,fg in zip(l["groups"],fixed["native_groups"]):
            ref=fg["ref"];basis="ISOLATED_PINNED_REVIEW" if ref=="HEAD" else "CACHED_REMOTE_TRACKING_BRANCH" if ref.startswith("refs/remotes/") else "LOCAL_NAMED_BRANCH"
            req(GROUP<=set(g)<=GROUP|{"dated_remote_comparison"} and g["basis"]==basis and g["ref"]==ref and g["policy_revision"]==fg["observed_revision"] and g["remote_current_verified"] is False and g["state"] in ("UNAVAILABLE","INCOMPLETE","OBSERVED","REF_MOVED_DURING_READ"),"P1 group identity")
            for key in ("observed_revision","checked_ref_revision"):req(g[key] is None or _hex(g[key],40),"P1 revision")
            if g["observed_revision"] is not None:
                req(g["observed_revision"]==(fg["observed_revision"] if ref=="HEAD" else g["checked_ref_revision"]),"P1 exact source basis")
            rr=fixed["observed_remote_identity"];comparison=g.get("dated_remote_comparison")
            if comparison is not None:
                req(_hex(rr.get("head"),40) and g["observed_revision"] is not None and comparison=={"state":"LOCAL_AT_DATED_REMOTE_PIN" if g["observed_revision"]==rr["head"] else "LOCAL_DIFFERS_FROM_DATED_REMOTE_PIN","observed_at_utc":rr["observed_at_utc"]},"P1 dated remote comparison");_clock(rr["observed_at_utc"],stamp)
            elif _hex(rr.get("head"),40) and g["observed_revision"] is not None:raise ValueError("missing P1 remote comparison")
            paths=fg["paths"];ls=g["sources"];req(type(ls) is list and [s["path"] for s in ls]==paths[:len(ls)],"P1 exact path set")
            counts={};duplicates=unparsed=boards=0
            for s in ls:
                path=s["path"];board=path.endswith("/tasks.md")
                req(ROW<=set(s)<=ROW|{"blob_oid","raw_sha256","bytes","task_counts","duplicate_task_ids","unparsed_markers"} and s["task_board"] is board and s["actual_acceptance_verified"] is False and s["state"] in ("OBSERVED","UNAVAILABLE"),"P1 source shape")
                if s["state"]=="OBSERVED":
                    req(_hex(s["blob_oid"],40) and _hex(s["raw_sha256"],64) and _count(s["bytes"]) and s["bytes"]<=4*1024*1024,"P1 observed object")
                    if board:
                        c=s["task_counts"];req(type(c) is dict and set(c)<=MARKS and all(_count(n) for n in c.values()) and _count(s["duplicate_task_ids"]) and _count(s["unparsed_markers"]) and c.get("unknown_duplicate_id",0)==s["duplicate_task_ids"],"P1 observed markers")
                        if g["state"]=="OBSERVED":
                            observed.add(path);boards+=1;duplicates+=s["duplicate_task_ids"];unparsed+=s["unparsed_markers"]
                            for k,n in c.items():counts[k]=counts.get(k,0)+n
                if not board:req(not set(s)&{"task_counts","duplicate_task_ids","unparsed_markers"},"non-board markers")
            if g["state"]=="OBSERVED":req(len(ls)==len(paths) and all(s["state"]=="OBSERVED" for s in ls) and g["observed_revision"] is not None,"P1 full observed group")
            if g["state"] in ("UNAVAILABLE","REF_MOVED_DURING_READ"):req(all(s["state"]=="UNAVAILABLE" for s in ls),"P1 failed group")
            groups.append({"basis":basis,"state":g["state"],"observed_boards":boards,"literal_marker_counts":counts if g["state"]=="OBSERVED" else None,"duplicate_task_ids":duplicates if g["state"]=="OBSERVED" else None,"unparsed_markers":unparsed if g["state"]=="OBSERVED" else None,"dated_remote_comparison":comparison,"remote_current_verified":False})
        req(l["observed_unique_task_boards"]==len(observed) and (l["state"]=="OBSERVED")==all(g["state"]=="OBSERVED" for g in l["groups"]),"P1 lane count binding")
        out.append({"label":label,"route":l["route"],"expected_unique_task_boards":EXPECTED[label],"observed_unique_task_boards":len(observed),"groups":groups,"state":l["state"],"actual_acceptance_verified":False,"current_milestone_status":"UNKNOWN"})
    total=sum(r["observed_unique_task_boards"] for r in out)
    req(seen==set(expected) and total==p["observed_unique_task_boards"],"P1 aggregate binding")
    return {"schema":SCHEMA,"source_report_sha256":expected_sha,"source_observed_at_utc":p["observed_at_utc"],"state":"HISTORICAL" if now-stamp>timedelta(hours=30) else "DATED_LOCAL_OBSERVATION","projects":7,"expected_unique_task_boards":49,"observed_unique_task_boards":total,"rows":out,"provider_calls":0,"remote_current_verified":False,"actual_acceptance_verified":False,"held_calculator":p["held_calculator"],"awm":p["awm"]}


def select_latest_summary(directory,policy_raw,now,prior=None):
    """Newest immutable native report only; caller persists returned watermark.

    An invalid/missing/retrograde latest report is unavailable, not permission
    to fall back to an older report as current. No historical row content is
    exposed on failure; the prior confirmed date/pin stays available.
    """
    from datetime import datetime,timezone
    from pathlib import Path
    import os,re,stat
    load_policy(policy_raw,now)
    watermark=None
    if prior is not None:
        req(type(prior) is dict and set(prior)=={"source_observed_at_utc","source_report_sha256"} and _hex(prior["source_report_sha256"],64),"P1 prior watermark")
        _clock(prior["source_observed_at_utc"],now);watermark=dict(prior)
    result={"state":"UNAVAILABLE","last_confirmed":watermark,"summary":None}
    try:
        root=Path(directory);st=root.lstat()
        req(root.is_absolute() and root.resolve(strict=True)==root and stat.S_ISDIR(st.st_mode) and st.st_uid==os.geteuid() and stat.S_IMODE(st.st_mode)==0o700,"P1 report directory custody")
        def candidates():
            names=[]
            for p in root.iterdir():
                if p.name.startswith("company-p1-local-source-"):
                    req(re.fullmatch(r"company-p1-local-source-\d{8}T\d{12}Z\.json",p.name) is not None,"P1 report filename")
                    names.append(p.name)
            return sorted(names)
        names=candidates()
        if not names:return result
        path=root/names[-1];before=path.lstat()
        req(path.resolve(strict=True)==path and stat.S_ISREG(before.st_mode) and before.st_uid==os.geteuid() and stat.S_IMODE(before.st_mode)==0o600 and before.st_nlink==1 and 0<before.st_size<=1024*1024,"private P1 report custody")
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
        with os.fdopen(fd,"rb") as f:
            raw=f.read(1024*1024+1);opened=os.fstat(f.fileno())
        after=path.lstat();identity=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
        req(identity(before)==identity(opened)==identity(after) and len(raw)==before.st_size and candidates()==names,"P1 report changed during read")
        v=project_p1_report(raw,sha(raw),policy_raw,now)
        at=_clock(v["source_observed_at_utc"],now)
        expected="company-p1-local-source-"+at.strftime("%Y%m%dT%H%M%S%fZ")+".json"
        req(path.name==expected,"P1 filename/time mismatch")
        mark={k:v[k] for k in ("source_observed_at_utc","source_report_sha256")}
        if watermark:
            prev=_clock(watermark["source_observed_at_utc"],now)
            req(at>=prev and (at!=prev or mark==watermark),"P1 watermark regression or conflict")
        return {"state":v["state"],"last_confirmed":mark,"summary":v}
    except (OSError,ValueError,TypeError,KeyError,UnicodeError,OverflowError,RecursionError,AttributeError):
        return result
