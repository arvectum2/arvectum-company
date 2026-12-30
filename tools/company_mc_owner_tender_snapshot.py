"""One owner-private atomic metadata writer; no DB/network/source collector."""
from datetime import datetime,timezone
import fcntl,json,os,stat,tempfile
from pathlib import Path
from tools.company_mc_owner_server import read_fixed,req,_TENDER_KEYS,_LIMIT
from tools.company_mc_owner_tenders_view import _dtr,_sibur,_manual,_soap,_combined
from tools.company_mc_dtr_active_shortlist import validate_projection
from tools.company_mc_owner_geh_shortlist import validate_geh_shortlist
from tools.company_mc_dtr_shadow_pointer import validate_display,validate_display_archive
from tools.company_mc_dtr_partial_attempt import (validate_progress, validate_against_archive,
    require_ingress, retain_unavailable, validate_progress_transition)

_VALIDATORS={"dtr_receipt":_dtr,"sibur_shortlist":_sibur,"soap_scope":_soap,
             "arvectum_manual":_manual,"sionika_combined":_combined,"dtr_active_export":validate_projection,"dtr_shadow_status":validate_display,"geh_shortlist":validate_geh_shortlist,"dtr_partial_attempt":validate_progress}
_FILENAME="owner-amc-tenders.json"


def _source_clock(key,value):
    if key=="dtr_receipt":raw=value["observed_at_utc"]
    elif key=="sibur_shortlist":raw=value["scope"]["evaluated_at_utc"]
    elif key=="soap_scope":raw=value["evaluated_at_utc"]
    elif key=="dtr_active_export":raw=value["observed_at_utc"]
    elif key=="arvectum_manual":raw=value["observed_at"]
    elif key=="geh_shortlist":raw=value["generated_at_utc"]
    elif key=="dtr_partial_attempt":raw=value["receipt"]["observed_at_utc"]
    else:
        row=value["sionika"].get("last_attempt")
        if row is None:return None
        raw=row[{"blocked":"finished_at","in_progress":"started_at","completed":"completed_at"}[row["status"]]]
    return datetime.fromisoformat(raw)


def _progress(old,new):
    """Compare original source clocks inside the destination lock."""
    if "dtr_shadow_status" in old:
        req("dtr_shadow_status" in new and ("dtr_active_export" not in old or "dtr_active_export" in new))
    for key in old.keys() & new.keys():
        a,b=old[key],new[key]
        if key=="dtr_partial_attempt":continue # exact typed transition checked inside writer lock
        if key=="dtr_shadow_status":
            for k in ("archive_observed_at_utc","last_publication_utc","last_attempt_observed_at_utc"):
                if a[k] is not None:req(b[k] is not None and datetime.fromisoformat(b[k])>=datetime.fromisoformat(a[k]))
            if a["archive_observed_at_utc"] is not None and datetime.fromisoformat(a["archive_observed_at_utc"])==datetime.fromisoformat(b["archive_observed_at_utc"]):
                req(a["archive_report_sha256"]==b["archive_report_sha256"] and a["archive_shortlist_sha256"]==b["archive_shortlist_sha256"])
            if a["last_attempt_observed_at_utc"] is not None and datetime.fromisoformat(a["last_attempt_observed_at_utc"])==datetime.fromisoformat(b["last_attempt_observed_at_utc"]):
                req(a["last_attempt_status"]==b["last_attempt_status"])
            continue
        at,bt=_source_clock(key,a),_source_clock(key,b)
        if key=="geh_shortlist":
            # Retain the immutable last admission through missing/blocked refreshes.
            # A same-clock replay after a gap cannot announce a new publication.
            req(bt>=at)
            plain_a={k:v for k,v in a.items() if k!="publication_state"}
            plain_b={k:v for k,v in b.items() if k!="publication_state"}
            if bt==at:
                req(plain_a==plain_b and not (a["publication_state"]!="ADMITTED" and b["publication_state"]=="ADMITTED"))
            if b["publication_state"]!="ADMITTED":req(plain_a==plain_b)
            previous={r["external_id"]:datetime.fromisoformat(r["observed_at_utc"]) for r in a["rows"]}
            req(all(datetime.fromisoformat(r["observed_at_utc"])>=previous[r["external_id"]]
                    for r in b["rows"] if r["external_id"] in previous))
            continue
        if at is not None and bt is not None:
            req(bt>=at and (bt!=at or a==b))
        if key=="dtr_receipt" and a.get("status")==b.get("status")=="OBSERVED":
            for profile in ("arvectum44","arvectum223"):
                x,y=a["snapshots"][profile],b["snapshots"][profile]
                if x.get("status")!="NO_RUN" and y.get("status")!="NO_RUN":
                    old_time=datetime.fromisoformat(x["last_record_change_utc"])
                    new_time=datetime.fromisoformat(y["last_record_change_utc"])
                    req(new_time>=old_time)
        if key=="sibur_shortlist":
            x,y=a["scope"],b["scope"]
            if x.get("observed_at_utc") is not None and y.get("observed_at_utc") is not None:
                req(datetime.fromisoformat(y["observed_at_utc"])>=datetime.fromisoformat(x["observed_at_utc"]))


def write_tender_inputs(directory,inputs,now):
    """Publish only already sourced and independently validated typed metadata."""
    req(type(now) is datetime and now.utcoffset() is not None and type(inputs) is dict and set(inputs)<=_TENDER_KEYS)
    now=now.astimezone(timezone.utc)
    for k,v in inputs.items():_VALIDATORS[k](v,now)
    if "geh_shortlist" in inputs:req(inputs["geh_shortlist"]["publication_state"]=="ADMITTED")
    if "dtr_partial_attempt" in inputs:
        validate_against_archive(inputs["dtr_partial_attempt"],inputs.get("dtr_active_export"),now)
        require_ingress(inputs["dtr_partial_attempt"],now)
    if "dtr_shadow_status" in inputs:
        validate_display_archive(inputs["dtr_shadow_status"],inputs.get("dtr_active_export"),now)
    obj={"schema":"company.mc.owner-tender-inputs/1","generated_at_utc":now.isoformat(),"inputs":dict(inputs)}
    d=Path(directory);req(d.is_absolute() and d.resolve(strict=True)==d)
    fd=os.open(d,os.O_RDONLY|os.O_NOFOLLOW|os.O_DIRECTORY)
    try:
        s=os.fstat(fd);req(stat.S_IMODE(s.st_mode)==0o700 and s.st_uid==os.geteuid())
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        path=d/_FILENAME
        before=None
        if os.path.lexists(path):
            before=path.lstat()
            prior=read_fixed(d,_FILENAME)
            req(type(prior) is dict and set(prior)==set(obj) and prior["schema"]==obj["schema"]
                and datetime.fromisoformat(prior["generated_at_utc"])<=now)
            if "geh_shortlist" in prior["inputs"] and "geh_shortlist" not in obj["inputs"]:
                retained=dict(prior["inputs"]["geh_shortlist"],publication_state="UNAVAILABLE_AFTER_ADMISSION")
                validate_geh_shortlist(retained,now)
                obj["inputs"]["geh_shortlist"]=retained
            previous=prior["inputs"];candidate=obj["inputs"]
            if "dtr_partial_attempt" in previous and "dtr_partial_attempt" not in candidate:
                candidate["dtr_partial_attempt"]=retain_unavailable(previous["dtr_partial_attempt"],candidate.get("dtr_active_export"),now)
            if "dtr_partial_attempt" in candidate:
                req(previous.get("dtr_active_export")==candidate.get("dtr_active_export"))
                validate_progress_transition(previous.get("dtr_partial_attempt"),candidate["dtr_partial_attempt"],
                    previous.get("dtr_active_export"),candidate.get("dtr_active_export"),now)
            if prior["inputs"]==obj["inputs"]:return "UNCHANGED"
            req(datetime.fromisoformat(prior["generated_at_utc"])<now)
            _progress(prior["inputs"],obj["inputs"])
        elif "dtr_partial_attempt" in obj["inputs"]:
            validate_progress_transition(None,obj["inputs"]["dtr_partial_attempt"],None,obj["inputs"].get("dtr_active_export"),now)
        b=(json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode("utf-8")
        req(0<len(b)<=_LIMIT)
        tfd,tmp=tempfile.mkstemp(prefix=".owner-amc-tenders-",dir=d)
        try:
            with os.fdopen(tfd,"wb") as f:f.write(b);f.flush();os.fsync(f.fileno())
            req(d.lstat().st_ino==s.st_ino and not d.is_symlink())
            if before is None:
                os.link(tmp,path);os.unlink(tmp)
            else:
                current=path.lstat();req(current==before or (
                    current.st_dev,current.st_ino,current.st_mtime_ns,current.st_ctime_ns,current.st_mode,current.st_nlink)==(
                    before.st_dev,before.st_ino,before.st_mtime_ns,before.st_ctime_ns,before.st_mode,before.st_nlink))
                os.replace(tmp,path)
            os.fsync(fd)
            req(read_fixed(d,_FILENAME)==obj)
            return "WRITTEN"
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
    finally:
        os.close(fd)
