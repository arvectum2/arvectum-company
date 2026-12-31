"""Project owner-held, authenticated exact main fetch receipts without network."""
from datetime import timedelta
from pathlib import Path
import hashlib,json,os,stat,subprocess
from tools.company_mc_p1_local_source_read import load_policy,sha,req,_clock,_hex,_unique,_nonfinite
from tools.native_spec_inventory import task_marker_observations

RAW_SCHEMA="company.mc.private-canonical-main-source-observation/1"
SUMMARY_SCHEMA="company.mc.owner-private-canonical-source-summary/1"
SCOPE={"Arvectum Skills":28,"Infrastructure":3}
ROOT={"schema","observed_at_utc","projects","provider_fetch_attempts","actual_acceptance_verified","working_branch_changed","auth_changed","public_push"}
LANE={"actual_acceptance_verified","advertised_fetched_commit","boards","fetch_attempts","fetch_completion_at_utc","fetch_exit_code","finished_at_utc","immutable_commit_verified","label","remote_ref","scope_boards","source_identity_state","started_at_utc","state"}
BOARD={"actual_acceptance_verified","blob_oid","bytes","duplicate_task_ids","path","raw_sha256","state","task_counts","unparsed_markers"}
MARKS={"open","checked_unverified","unknown_duplicate_id","unknown_marker"}

def _count(n):return type(n) is int and 0<=n<=10**7

def _parse(raw,pin,policy_raw,now):
    policy=load_policy(policy_raw,now)
    req(type(raw) is bytes and 0<len(raw)<=1024*1024 and _hex(pin,64) and sha(raw)==pin,"private canonical receipt pin")
    v=json.loads(raw,object_pairs_hook=_unique,parse_constant=_nonfinite)
    req(type(v) is dict and set(v)==ROOT and v["schema"]==RAW_SCHEMA and type(v["provider_fetch_attempts"]) is int and v["provider_fetch_attempts"]==2 and all(v[k] is False for k in ("actual_acceptance_verified","working_branch_changed","auth_changed","public_push")),"exact two read-only receipts")
    point=_clock(v["observed_at_utc"],now)
    lanes={l["label"]:l for l in policy["lanes"] if l["label"] in SCOPE}
    req(set(lanes)==set(SCOPE) and type(v["projects"]) is list and len(v["projects"])==2,"two private main identities")
    seen=set();rows=[]
    for l in v["projects"]:
        label=l["label"];req(type(l) is dict and set(l)==LANE and label in SCOPE and label not in seen and type(l["scope_boards"]) is int and l["scope_boards"]==SCOPE[label] and l["state"]=="OBSERVED" and type(l["fetch_attempts"]) is int and l["fetch_attempts"]==1 and type(l["fetch_exit_code"]) is int and l["fetch_exit_code"]==0 and l["immutable_commit_verified"] is True and l["actual_acceptance_verified"] is False and l["remote_ref"]=="refs/heads/main" and l["source_identity_state"]=="AUTHORIZED_PRIVATE_MAIN_FETCHED_EXACT_REF" and _hex(l["advertised_fetched_commit"],40),"exact verified private main receipt")
        seen.add(label);end=_clock(l["finished_at_utc"],point);fetched=_clock(l["fetch_completion_at_utc"],end);_clock(l["started_at_utc"],fetched)
        fixed={x for g in lanes[label]["native_groups"] for x in g["paths"] if x.endswith("/tasks.md")}
        boards=l["boards"];req(type(boards) is list and len(boards)==len(fixed)==SCOPE[label] and {b["path"] for b in boards}==fixed,"exact board identity set")
        counts={};duplicates=unparsed=0
        for b in boards:
            req(type(b) is dict and set(b)==BOARD and b["state"]=="OBSERVED" and b["actual_acceptance_verified"] is False and _hex(b["blob_oid"],40) and _hex(b["raw_sha256"],64) and _count(b["bytes"]) and b["bytes"]<=4*1024*1024,"committed board proof")
            c=b["task_counts"];req(type(c) is dict and set(c)<=MARKS and all(_count(n) for n in c.values()) and _count(b["duplicate_task_ids"]) and _count(b["unparsed_markers"]) and c.get("unknown_duplicate_id",0)==b["duplicate_task_ids"],"literal marker proof")
            duplicates+=b["duplicate_task_ids"];unparsed+=b["unparsed_markers"]
            for k,n in c.items():counts[k]=counts.get(k,0)+n
        rows.append({"label":label,"state":"OBSERVED","attempts":1,"exit":0,"immutable_commit_verified":True,"source_observed_at_utc":l["fetch_completion_at_utc"],"boards":len(boards),"expected":SCOPE[label],"literal_marker_counts":counts,"duplicate_ids":duplicates,"unparsed":unparsed,"failure_kind":None})
    req(seen==set(SCOPE),"complete private receipt identities")
    return v,lanes,rows

def project_private_canonical(raw,pin,policy_raw,now):
    _,_,rows=_parse(raw,pin,policy_raw,now)
    return {"schema":SUMMARY_SCHEMA,"source_report_sha256":pin,"actual_acceptance_verified":False,"rows":rows}

def display_freshness(summary,now):
    """No polling or retiming: classify only the original dated receipt."""
    req(summary["schema"]==SUMMARY_SCHEMA and summary["actual_acceptance_verified"] is False,"private source display scope")
    return {r["label"]:("HISTORICAL" if now-_clock(r["source_observed_at_utc"],now)>timedelta(hours=30) else "DATED_REMOTE_OBSERVATION") for r in summary["rows"]}

def verify_held_private_objects(raw,pin,policy_raw,now,custody_root):
    """Optional native independent replay from already fetched owner-private bare objects."""
    v,lanes,_=_parse(raw,pin,policy_raw,now);root=Path(custody_root)
    def private_dir(path):
        s=path.lstat();req(path.resolve(strict=True)==path and stat.S_ISDIR(s.st_mode) and s.st_uid==os.geteuid() and stat.S_IMODE(s.st_mode)==0o700,"owner-private Git custody")
    private_dir(root)
    env={"PATH":"/usr/bin:/bin","HOME":str(Path.home()),"GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":"/dev/null","GIT_TERMINAL_PROMPT":"0","GIT_NO_LAZY_FETCH":"1","GIT_ASKPASS":"/usr/bin/false","GIT_SSH_COMMAND":"/usr/bin/false","LC_ALL":"C"}
    for lane in v["projects"]:
        loc=root/(lanes[lane["label"]]["repository_identity"]+".git");private_dir(loc)
        def read(*args):
            q=subprocess.run(["/usr/bin/git","--no-replace-objects","-c","credential.helper=","-c","core.hooksPath=/dev/null","-c","protocol.allow=never","-C",str(loc),*args],stdin=subprocess.DEVNULL,capture_output=True,timeout=8,env=env)
            req(q.returncode==0 and len(q.stdout)<=4*1024*1024,"held Git object read");return q.stdout
        req(read("rev-parse","--is-bare-repository").strip()==b"true","isolated bare object custody")
        commit=lane["advertised_fetched_commit"];req(read("rev-parse","--verify","refs/heads/observed-main^{commit}").decode().strip()==commit,"advertised fetched head mismatch")
        for b in lane["boards"]:
            oid=read("rev-parse","--verify",commit+":"+b["path"]).decode().strip();req(oid==b["blob_oid"],"held board path mismatch")
            size=read("cat-file","-s",oid);req(size.strip().isdigit() and int(size)==b["bytes"],"held board size mismatch")
            data=read("cat-file","blob",oid)
            req(len(data)==b["bytes"] and sha(data)==b["raw_sha256"] and hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()==oid,"held board digest mismatch")
            mark=task_marker_observations(data.decode("utf-8"));req(mark["task_counts"]==b["task_counts"] and len(mark["duplicate_ids"])==b["duplicate_task_ids"] and len(mark["unparsed_markers"])==b["unparsed_markers"],"held literal marker mismatch")
    return {"source_report_sha256":pin,"exact_boards_verified":sum(SCOPE.values()),"provider_calls":0,"objects_verified":True,"actual_acceptance_verified":False}
