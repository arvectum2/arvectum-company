"""Read one complete admitted pilot run and refresh only its local metrics."""
from dataclasses import dataclass, field
from datetime import datetime,timedelta,timezone
import hashlib,json,os,re
from tools.company_mc_watcher_report_select import (
    _directory,_private,_seal,_read_report,_flags,MAX_ENTRIES,MAX_REPORT_BYTES,
)
from tools.company_mc_pilot_report import _local_shape,_bytes,_watch
from tools.company_mc_owner_sources_view import _decode,_require,_hex,_time,_count,render_section

_NAME=re.compile(r"amc-pilot-(\d{8}T\d{12}Z)")
_INPUTS={"inventory","base_report","config"}
_HTML_LIMIT=32*1024*1024  # same bound as existing pilot producer
_MAX_AGE=timedelta(hours=30)  # same accepted pilot cadence horizon
_ID=("project_id","source_scope","repository","path")
_MARKERS={"checked_unverified","open","unknown_duplicate_id","unknown_marker","unparsed_marker_rows","marker_occurrences"}


def _sha(b):return hashlib.sha256(b).hexdigest()


def _json(raw):
    _require(type(raw) is bytes and 0<len(raw)<=MAX_REPORT_BYTES,"pilot JSON size")
    def unique(pairs):
        d={}
        for k,v in pairs:
            _require(k not in d,"pilot duplicate key")
            d[k]=v
        return d
    def invalid(_):raise ValueError("pilot nonfinite input")
    return json.loads(raw,object_pairs_hook=unique,parse_constant=invalid)


def _latest(fd):
    chosen=None
    with os.scandir(fd) as entries:
        for n,e in enumerate(entries,1):
            _require(n<=MAX_ENTRIES,"approved pilot directory entry limit")
            m=_NAME.fullmatch(e.name)
            if not m:continue
            stamp=datetime.strptime(m[1],"%Y%m%dT%H%M%S%fZ").replace(tzinfo=timezone.utc)
            if chosen is None or stamp>chosen[0]:chosen=(stamp,e.name)
    _require(chosen is not None,"no matching complete pilot candidate")
    return chosen


def _html_digest(fd):
    name="report.html"
    before=os.stat(name,dir_fd=fd,follow_symlinks=False)
    # Existing helper's owner/link/type policy, using the pilot producer's
    # approved HTML size bound rather than the report JSON size bound.
    import stat
    _require(stat.S_ISREG(before.st_mode) and before.st_uid==os.geteuid()
             and before.st_nlink==1 and not before.st_mode&0o077
             and 0<before.st_size<=_HTML_LIMIT,"private pilot HTML custody")
    f=os.open(name,_flags("O_NOFOLLOW","O_NONBLOCK","O_CLOEXEC"),dir_fd=fd)
    try:
        _require(_seal(before)==_seal(os.fstat(f)),"pilot HTML changed before read")
        h=hashlib.sha256();total=0
        while True:
            b=os.read(f,min(65536,_HTML_LIMIT+1-total))
            if not b:break
            h.update(b);total+=len(b);_require(total<=_HTML_LIMIT,"pilot HTML size")
        _require(total==before.st_size and _seal(before)==_seal(os.fstat(f))
                 ==_seal(os.stat(name,dir_fd=fd,follow_symlinks=False)),"pilot HTML changed")
        return h.hexdigest(),total
    finally:os.close(f)


@dataclass(frozen=True)
class PilotDetailRun:
    name:str
    receipt_raw:bytes=field(repr=False)
    report_raw:bytes=field(repr=False)
    html_sha256:str
    html_bytes:int


def validate_run(run,expected_inputs,now,*,require_current=True):
    _require(type(run) is PilotDetailRun and type(now) is datetime and now.utcoffset() is not None,
             "explicit pilot run and clock")
    _require(type(expected_inputs) is dict and set(expected_inputs)==_INPUTS
             and all(_hex(v,64) for v in expected_inputs.values()),"independent input pins")
    r=_json(run.receipt_raw);p=_json(run.report_raw)
    _require(r["schema"]=="company.mc.pilot-run-receipt/1" and r["status"]=="complete"
             and r["run_name"]==run.name and r["input_sha256"]==expected_inputs,
             "pilot receipt scope or inputs")
    _require(all(r[k] is False for k in ("remote_current_verified","actual_acceptance_verified","execution_authorized")),
             "pilot receipt authority")
    m=_NAME.fullmatch(run.name);_require(m is not None,"pilot name")
    prepared=_time(r["prepared_at"],now);assessed=_time(r["assessed_at"],prepared)
    scanned=_time(r["watch_scanned_at"],assessed)
    _require(prepared==datetime.strptime(m[1],"%Y%m%dT%H%M%S%fZ").replace(tzinfo=timezone.utc)
             and prepared-scanned<=_MAX_AGE and (not require_current or now-prepared<=_MAX_AGE),"pilot clock or stale")
    _require(r["outputs"]=={"report-input.json":{"sha256":_sha(run.report_raw),"bytes":len(run.report_raw)},
                              "report.html":{"sha256":run.html_sha256,"bytes":run.html_bytes}}
             and _hex(run.html_sha256,64) and type(run.html_bytes) is int and 0<run.html_bytes<=_HTML_LIMIT,
             "pilot published output mismatch")
    w=p["source_watch_summary"];_watch(w)
    _require(w["report_sha256"]==r["watch_report_sha256"] and _hex(r["watch_report_sha256"],64)
             and _time(w["scanned_at"],assessed)==scanned and _time(w["assessed_at"],assessed)==assessed,
             "pilot watch binding")
    wrapper=p["local_board_review"];manifest,local=_local_shape(wrapper,p)
    _require(wrapper["receipt_report_sha256"]==_sha(_bytes(local))
             and wrapper["pilot_provenance"]["watch_report_sha256"]==r["watch_report_sha256"],
             "pilot local binding")
    return p,r,manifest,local


def _read_run(fd,root,name):
    before=os.stat(name,dir_fd=fd,follow_symlinks=False);_private(before,directory=True)
    child=os.open(name,_flags("O_DIRECTORY","O_NOFOLLOW","O_CLOEXEC"),dir_fd=fd)
    try:
        _require(_seal(before)==_seal(os.fstat(child)),"pilot directory changed")
        receipt=_read_report(child,"receipt.json")
        report=_read_report(child,"report-input.json")
        h,n=_html_digest(child)
        _require(_seal(before)==_seal(os.fstat(child))
                 ==_seal(os.stat(name,dir_fd=fd,follow_symlinks=False))
                 and _seal(root)==_seal(os.fstat(fd)),"pilot selection changed")
    finally:os.close(child)
    return PilotDetailRun(name,receipt,report,h,n)


def select_latest_pilot_run(approved_dir,expected_inputs,now):
    """No fallback: newest matching path must be owner-private and complete."""
    fd=_directory(approved_dir)
    try:
        root=os.fstat(fd);_private(root,directory=True)
        _,name=_latest(fd)
        run=_read_run(fd,root,name)
    finally:os.close(fd)
    validate_run(run,expected_inputs,now)
    return run


def read_pinned_pilot_run(approved_dir,run_name,receipt_pin,expected_inputs,now):
    """Open exactly the independently admitted historical baseline, not 'latest'."""
    _require(type(run_name) is str and _NAME.fullmatch(run_name) is not None
             and _hex(receipt_pin,64),"explicit historical pilot pin")
    fd=_directory(approved_dir)
    try:
        root=os.fstat(fd);_private(root,directory=True)
        run=_read_run(fd,root,run_name)
    finally:os.close(fd)
    _require(_sha(run.receipt_raw)==receipt_pin,"historical receipt pin")
    validate_run(run,expected_inputs,now,require_current=False)
    return run


def _metrics(report,receipt,manifest,local,now):
    prepared=_time(receipt["prepared_at"],now)
    assessed=_time(receipt["assessed_at"],prepared)
    wrapper=report["local_board_review"]
    _require(len(manifest)==41 and wrapper["pilot_provenance"]["retained_nonpilot_paths"]==0
             and wrapper["pilot_provenance"]["fresh_local_report_sha256"]==wrapper["receipt_report_sha256"],
             "approved complete pilot scope")
    _require(not local["missing"],"missing pilot source")
    revs=receipt["local_revision_observations"]
    _require(type(revs) is list and len(revs)==3,"pilot repository scope")
    commits={}
    for r in revs:
        repo=r["repository"]
        _require(type(repo) is str and repo not in commits and _hex(r["local_commit"],40)
                 and r["revision_kind"]=="local_tracking_ref"
                 and r["revision_state"]=="local_tracking_ref_observed"
                 and r["remote_current_verified"] is False
                 and assessed<=_time(r["selection_at"],prepared),"pilot local revision")
        commits[repo]=r["local_commit"]
    _require(set(commits)=={r["repository"] for r in manifest},"pilot repository membership")
    rr=local["receipt_review"]
    results={}
    for x in rr["source_results"]:
        key=tuple(x[k] for k in _ID)
        _require(x["status"] in {"unchanged_text_counted","changed_text_counted"}
                 and x["current_commit"]==commits[x["repository"]],"pilot path not counted")
        f=x["supplied_current_fingerprint"];prior=x["prior_fingerprint"]
        _require(type(f) is dict and set(f)=={"blob_oid","sha256","bytes"}
                 and _hex(f["blob_oid"],40) and _hex(f["sha256"],64)
                 and type(f["bytes"]) is int and f["bytes"]>=0,"pilot current fingerprint")
        same=f==prior
        _require((f["sha256"]==prior["sha256"])==(f["blob_oid"]==prior["blob_oid"])
                 and (f["sha256"]!=prior["sha256"] or same),"pilot contradictory fingerprint")
        _require((x["status"]=="unchanged_text_counted")==same and
                 (x["current_commit"]!=x["base_commit"] or same),"pilot fingerprint state")
        at=_time(x["supplied_observed_utc"],prepared)
        _require(assessed<=at and type(x["counts"]) is dict
                 and set(x["counts"])==_MARKERS
                 and all(_count(v) is not None for v in x["counts"].values()),"pilot path counts or clock")
        results[key]=x
    groups=rr["project_scope_summaries"]
    _require(len(groups)==3 and len({g["project_id"] for g in groups})==3,"pilot group identity")
    metrics={}
    for g in groups:
        rows=[r for r in results.values() if r["project_id"]==g["project_id"] and r["source_scope"]==g["source_scope"]]
        _require(len(rows)>0 and len(rows)==g["expected_prior_paths"]==g["counted_paths"]
                 and g["paths_without_recomputed_counts"]==0,"pilot partial group")
        c=g["counts"]
        _require(type(c) is dict and set(c)==_MARKERS
                 and all(_count(c[k]) is not None and sum(r["counts"][k] for r in rows)==c[k]
                         for k in _MARKERS),"pilot aggregate mismatch")
        times=[_time(r["supplied_observed_utc"],prepared) for r in rows]
        metrics[g["project_id"]]={"boards":len(rows),"open":c["open"],"unparsed":c["unparsed_marker_rows"],
                                  "at":max(times).isoformat(),"first_at":min(times).isoformat()}
    _require(sum(v["boards"] for v in metrics.values())==41,"pilot board sum")
    return metrics,results


def refresh_local_projection(*,projection_raw,projection_pin,prior_run,prior_receipt_pin,latest_run,expected_inputs,now):
    """Replace only local pilot metrics after exact source validation.

    An old run remains a dated baseline, not a current source. Incomplete
    latest runs fail; caller may retain the independently admitted dated
    baseline with explicit unavailable state, never retime older observations.
    """
    p=_decode(projection_raw,projection_pin);render_section(p)
    _require(type(prior_run) is PilotDetailRun and _hex(prior_receipt_pin,64)
             and _sha(prior_run.receipt_raw)==prior_receipt_pin,"independent prior receipt pin")
    before,br,bm,bl=validate_run(prior_run,expected_inputs,now,require_current=False)
    after,ar,am,al=validate_run(latest_run,expected_inputs,now)
    _require(_time(ar["prepared_at"],now)>=_time(br["prepared_at"],now)
             and bm==am,"pilot source scope or time regression")
    if ar["prepared_at"]==br["prepared_at"]:
        _require(prior_run==latest_run,"same timestamp different pilot")
    old_watch=_time(br["watch_scanned_at"],now);new_watch=_time(ar["watch_scanned_at"],now)
    _require(new_watch>=old_watch and ((new_watch==old_watch)==
             (ar["watch_report_sha256"]==br["watch_report_sha256"])),"pilot watch source regression or rewrite")
    unchanging=set(before)-{"local_board_review","source_watch_summary"}
    _require(set(before)==set(after) and all(before[k]==after[k] for k in unchanging),
             "unexpected nonpilot source change")
    old,oldrows=_metrics(before,br,bm,bl,now)
    new,newrows=_metrics(after,ar,am,al,now)
    _require(set(old)==set(new) and set(oldrows)==set(newrows),"pilot project or board drift")
    for key,x in oldrows.items():
        y=newrows[key];at=_time(x["supplied_observed_utc"],now);bt=_time(y["supplied_observed_utc"],now)
        _require(bt>=at and (bt!=at or x==y),"pilot board clock regression or same-clock rewrite")
    labels={c["project_id"]:c["label"] for c in before["projection"]["cards"]}
    _require(len(labels)==23 and len(set(labels.values()))==23 and set(old)<=set(labels)
             and set(before["local_board_review"]["pilot_provenance"]["pilot_project_labels"])
                 ==set(after["local_board_review"]["pilot_provenance"]["pilot_project_labels"])
                 =={labels[i] for i in old},"pilot portfolio identity")
    bylabel={r["label"]:r for r in p["rows"]}
    _require(len(bylabel)==23 and set(bylabel)==set(labels.values()),"projection label mismatch")
    for pid,label in labels.items():
        _require(bylabel[label]["local_pilot"]==old.get(pid),"baseline pilot metric mismatch")
        if pid in new:bylabel[label]["local_pilot"]=new[pid]
    render_section(p)
    return {"schema":"company.mc.owner-project-local-pilot/1",
            "state":"UNCHANGED_LOCAL_METRICS" if old==new else "REFRESHED_LOCAL_METRICS",
            "source_run_name":latest_run.name,"source_receipt_sha256":_sha(latest_run.receipt_raw),
            "source_report_sha256":_sha(latest_run.report_raw),"source_prepared_at":ar["prepared_at"],
            "source_watch_sha256":ar["watch_report_sha256"],"source_watch_scanned_at":ar["watch_scanned_at"],
            "baseline_projection_sha256":projection_pin,"baseline_pilot_receipt_sha256":prior_receipt_pin,
            "baseline_pilot_report_sha256":_sha(prior_run.report_raw),
            "baseline_watch_sha256":br["watch_report_sha256"],"baseline_watch_scanned_at":br["watch_scanned_at"],
            "scope":{"projects":3,"boards":41},"projection":p,"primary_promotions":0,
            "actual_acceptance_verified":False,"remote_current_verified":False,
            "complete_company_coverage":False,"execution_authorized":False}


def validate_local_projection_envelope(value,*,baseline_projection_raw,baseline_pin,
                                       prior_receipt_pin,prior_report_pin,prior_watch_sha256,prior_watch_scanned_at,now):
    """Validate the bounded output of the independently configured pilot reader.

    The reader authenticates the local output group by its exact receipt and
    supplied producer inputs; this read-side guard checks the private
    publication against the fixed admitted projection and prior source pins.
    No independent source content authentication is inferred from an envelope.
    """
    fields={"schema","state","source_run_name","source_receipt_sha256","source_report_sha256",
            "source_prepared_at","source_watch_sha256","source_watch_scanned_at","baseline_projection_sha256",
            "baseline_pilot_receipt_sha256","baseline_pilot_report_sha256","baseline_watch_sha256","baseline_watch_scanned_at","scope","projection",
            "primary_promotions","actual_acceptance_verified","remote_current_verified",
            "complete_company_coverage","execution_authorized"}
    _require(type(value) is dict and set(value)==fields and value["schema"]=="company.mc.owner-project-local-pilot/1",
             "local projection envelope shape")
    _require(value["baseline_projection_sha256"]==baseline_pin
             and _hex(prior_receipt_pin,64) and value["baseline_pilot_receipt_sha256"]==prior_receipt_pin
             and _hex(prior_report_pin,64) and value["baseline_pilot_report_sha256"]==prior_report_pin
             and _hex(prior_watch_sha256,64) and value["baseline_watch_sha256"]==prior_watch_sha256
             and value["baseline_watch_scanned_at"]==prior_watch_scanned_at
             and all(_hex(value[k],64) for k in ("source_receipt_sha256","source_report_sha256","source_watch_sha256")),
             "local projection source pins")
    _require(value["scope"]=={"projects":3,"boards":41} and type(value["primary_promotions"]) is int
             and value["primary_promotions"]==0 and all(value[k] is False for k in
             ("actual_acceptance_verified","remote_current_verified","complete_company_coverage","execution_authorized")),
             "local projection scope")
    _require(type(now) is datetime and now.utcoffset() is not None,"explicit envelope clock")
    prepared=_time(value["source_prepared_at"],now)
    scanned=_time(value["source_watch_scanned_at"],prepared)
    old_scan=_time(prior_watch_scanned_at,now)
    _require(scanned>=old_scan and ((scanned==old_scan)==(value["source_watch_sha256"]==prior_watch_sha256)),
             "local projection watch source regression or rewrite")
    m=_NAME.fullmatch(value["source_run_name"])
    _require(m is not None and prepared==datetime.strptime(m[1],"%Y%m%dT%H%M%S%fZ").replace(tzinfo=timezone.utc)
             and prepared-scanned<=_MAX_AGE and now-prepared<=_MAX_AGE,"local projection stale or source clock")
    old=_decode(baseline_projection_raw,baseline_pin);new=value["projection"]
    render_section(old);render_section(new)
    _require(set(old)==set(new) and all(old[k]==new[k] for k in old if k!="rows"),"nonlocal projection drift")
    oldrows={r["label"]:r for r in old["rows"]};newrows={r["label"]:r for r in new["rows"]}
    _require(len(oldrows)==len(newrows)==23 and set(oldrows)==set(newrows),"projection identity")
    changed=False;counted=boards=0
    for label,a in oldrows.items():
        b=newrows[label]
        _require(set(a)==set(b) and all(a[k]==b[k] for k in a if k!="local_pilot"),"nonlocal row drift")
        x,y=a["local_pilot"],b["local_pilot"]
        if x is None:
            _require(y is None,"new local project promotion");continue
        counted+=1
        _require(type(y) is dict and set(x)==set(y)=={"boards","open","unparsed","at","first_at"}
                 and y["boards"]==x["boards"] and type(y["boards"]) is int and y["boards"]>0
                 and _count(y["open"]) is not None and _count(y["unparsed"]) is not None,"local metrics scope")
        boards+=y["boards"]
        amax=_time(x["at"],now);amin=_time(x["first_at"],amax)
        bmax=_time(y["at"],prepared);bmin=_time(y["first_at"],bmax)
        _require(bmax>=amax and bmin>=amin and (bmax!=amax or y==x),"local metric clock regression")
        changed|=x!=y
    _require((counted,boards)==(3,41) and value["state"]==
             ("REFRESHED_LOCAL_METRICS" if changed else "UNCHANGED_LOCAL_METRICS"),"local metric count or state")
    return new
