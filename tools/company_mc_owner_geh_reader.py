"""Read completed immutable GEH report from one admitted local source writer."""
import hashlib,os,stat
from pathlib import Path
from datetime import datetime,timezone
import re
from tools.company_mc_owner_geh_shortlist import (
    _json,req,digest,utc,RECOVERED,project_geh_shortlist,
)

def sha(b):return hashlib.sha256(b).hexdigest()

def _state(s):return (s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def _directory(path):
    p=Path(path);req(p.is_absolute() and p.resolve(strict=True)==p)
    s=p.lstat();req(stat.S_ISDIR(s.st_mode) and s.st_uid==os.geteuid() and stat.S_IMODE(s.st_mode)==0o700)
    return p

def _file(path,limit=2_000_000,*,private=True):
    p=Path(path);req(p.is_absolute() and p.resolve(strict=True)==p)
    s=p.lstat();req(stat.S_ISREG(s.st_mode) and s.st_uid==os.geteuid() and s.st_nlink==1 and 0<s.st_size<=limit)
    req(stat.S_IMODE(s.st_mode)==0o600 if private else stat.S_IMODE(s.st_mode) in (0o600,0o644))
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        before=os.fstat(f.fileno());req(_state(before)==_state(s))
        b=f.read(limit+1);req(len(b)==s.st_size and _state(os.fstat(f.fileno()))==_state(before))
    req(_state(p.lstat())==_state(s));return b

def read_immutable_run(root,now,*,logical_root=None,expected_receipt_sha256=None):
    """Read one coherent latest completed attempt and immutable report.

    Caller must independently admit source writer; explicit pin supported for
    exact held preview and activation. No fallback to last_success if blocked.
    """
    r=_directory(root);leaf=r/"last_success.json";attempt=r/"last_attempt.json"
    raw=_file(leaf);req(_file(attempt)==raw)
    pin=sha(raw)
    if expected_receipt_sha256 is not None:req(digest(expected_receipt_sha256) and pin==expected_receipt_sha256)
    receipt=_json(raw);rid=receipt["run_id"]
    req(receipt["status"]=="completed" and type(rid) is str and re.fullmatch(r"\d{8}T\d{12}Z",rid) is not None)
    run=_directory(_directory(r/"runs")/rid);immutable=run/"receipt.json";report=run/"commercial-watch.json"
    allowed={str(report)}
    if logical_root is not None:
        p=Path(logical_root);req(p.is_absolute() and p.resolve(strict=True)==r)
        allowed.add(str(p/"runs"/rid/"commercial-watch.json"))
    req(receipt["report_json"] in allowed and _file(immutable)==raw)
    body=_file(report)
    v=project_geh_shortlist(raw,body,pin,now)
    req(_file(leaf)==raw and _file(attempt)==raw and _file(immutable)==raw and _file(report)==body)
    return v

def read_admitted_geh(root,now,*,logical_root,activation_path,plist_path,
                      plan_sha256,plist_sha256,recovery_state_sha256,recovery_plan_sha256,
                      expected_receipt_sha256=None):
    """Production boundary: only the separately approved source writer and held recovery."""
    for pin in (plan_sha256,plist_sha256,recovery_state_sha256,recovery_plan_sha256):req(digest(pin))
    activation=Path(activation_path);_directory(activation.parent)
    a_raw=_file(activation,private=False);a=_json(a_raw)
    req(type(a) is dict and set(a)=={"schema","plan_sha256","active_plist_sha256","schedule_local","kickstart","new_vendor_capture","verified_utc"}
        and a["schema"]=="ta.commercial-watch-held-recovery-activation/1" and a["plan_sha256"]==plan_sha256
        and a["active_plist_sha256"]==plist_sha256 and a["schedule_local"]=="06:20"
        and a["kickstart"] is False and a["new_vendor_capture"] is False
        and utc(a["verified_utc"])<=now.astimezone(timezone.utc))
    plist=Path(plist_path);req(sha(_file(plist,private=False))==plist_sha256)
    v=read_immutable_run(root,now,logical_root=logical_root,expected_receipt_sha256=expected_receipt_sha256)
    if v["capture_status"]==RECOVERED:
        rec=v["recovery"]
        req(rec["recovery_state_sha256"]==recovery_state_sha256 and rec["recovery_plan_sha256"]==recovery_plan_sha256)
    # Existing initial held report can precede activation by seconds; normal
    # later reports cannot predate the activation of this precise source writer.
    if v["capture_status"]!=RECOVERED:req(utc(v["generated_at_utc"])>=utc(a["verified_utc"]))
    req(_file(activation,private=False)==a_raw and sha(_file(plist,private=False))==plist_sha256)
    return v
