"""Read native sealed scoped DTR shadow output; never dispatch or call a provider."""
from pathlib import Path
from datetime import datetime,timedelta,timezone,date
import hashlib,os,re,stat
from tools.company_mc_dtr_active_shortlist import decode,digest,utc,count,require,read_active_export

LATEST="tender.dtr-soap-owner-latest/1"
ATTEMPT="tender.dtr-soap-shadow-attempt/1"
SCOPE={"regions":["77","78"],"document_types":["epNotificationEF2020","epNotificationEZK2020","epNotificationEOK2020","purchaseNotice"],
       "first_day":"2026-12-27","last_allowed_day":"2026-12-29","vendor_cutoff_utc":"2026-12-31T00:00:00+00:00",
       "planned_cells_per_day":8,"max_listing_cells":24}
CELL_STATES={"MISSING","READY","PENDING","VERIFIED","REVIEW","NOT_DUE"}
TERMINAL={"PASS","NO_WORK","DAILY_TICK_CAP","PAUSE_RESOURCE","PAUSED","HOLD","HOLD_SOURCE_REVIEW"}
ATTEMPTS=TERMINAL|{"STOPPED_OWNER_OR_REVIEW","PILOT_EXPIRED","HOLD_PREVIOUS_INCOMPLETE_TICK","HOLD_CLOCK_OR_RECEIPT","HOLD_INPUT_OR_EVIDENCE"}
HISTORICAL={"PRIZ-2026-12-25-78","RI223-2026-12-25-77","PRIZ-2026-12-26-77","RI223-2026-12-26-77"}
_KEYS={"schema","tick_intent_sha256","tick_at_utc","publication_utc","observed_at_utc","scope","started_cells_not_exact_post_counts",
       "status","closed_through","plan_sha256","plan_roll","coverage","governor_cap","daily_tick_used_utc","daily_tick_cap","per_cell_archive_cap",
       "report_dir","report_sha256","active_shortlist_sha256","current_market_complete"}
_COVER_KEYS={"states","verified_archives","pending_archives","documents","review_cells","rate_limit_until_utc","oldest_incomplete","cells"}


def sha(b):return hashlib.sha256(b).hexdigest()


def _id(s):return (s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)


def _dir(p):
    p=Path(p);require(p.is_absolute() and p.resolve(strict=True)==p)
    fd=os.open(p,os.O_DIRECTORY|os.O_NOFOLLOW|os.O_RDONLY)
    try:
        s=os.fstat(fd);require(s.st_uid==os.geteuid() and stat.S_IMODE(s.st_mode)==0o700)
        return p,fd,s
    except BaseException:os.close(fd);raise


def _leaf(fd,ds,n):
    f=os.open(n,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
    try:
        s=os.fstat(f);require(stat.S_ISREG(s.st_mode) and s.st_uid==ds.st_uid and s.st_nlink==1
           and stat.S_IMODE(s.st_mode)==0o600 and 0<s.st_size<=65536)
        b=bytearray()
        while len(b)<=65536:
            q=os.read(f,65537-len(b))
            if not q:break
            b.extend(q)
        require(len(b)==s.st_size and _id(s)==_id(os.fstat(f))==_id(os.stat(n,dir_fd=fd,follow_symlinks=False)))
        return bytes(b),s
    finally:os.close(f)


def _current_cell(x):
    if type(x) is not str:return False
    m=re.fullmatch(r"(PRIZ|RI223)-(2026-12-(?:27|28|29))-(77|78)(?:-(epNotificationEZK2020|epNotificationEOK2020))?",x)
    return m is not None and (m[1]=="PRIZ" or m[4] is None)


def _parse_pointer(v,home,now):
    require(type(v) is dict and set(v)==_KEYS and v["schema"]==LATEST and v["current_market_complete"] is False
            and v["scope"]==SCOPE and v["status"] in TERMINAL)
    require(all(digest(v[k]) for k in ("tick_intent_sha256","plan_sha256","report_sha256","active_shortlist_sha256")))
    tick=utc(v["tick_at_utc"],now);seen=utc(v["observed_at_utc"],now);published=utc(v["publication_utc"],now)
    require(tick<=seen<=published and tick<utc(SCOPE["vendor_cutoff_utc"]))
    require(v["closed_through"]==(tick.astimezone(timezone.utc).date()-timedelta(days=1)).isoformat())
    entry="tick-"+tick.isoformat(timespec="microseconds").replace(":","")
    reports=home/"reports";output=reports/("report-"+entry)
    require(type(v["report_dir"]) is str and Path(v["report_dir"])==output and output.resolve(strict=True)==output)
    require(v["daily_tick_cap"]==48 and type(v["daily_tick_cap"]) is int and v["per_cell_archive_cap"]==16
            and type(v["per_cell_archive_cap"]) is int and count(v["daily_tick_used_utc"])>=1 and count(v["governor_cap"])>=0)
    require(v["plan_roll"] is None or type(v["plan_roll"]) is dict)
    starts=v["started_cells_not_exact_post_counts"]
    require(type(starts) is dict and all(k in ("2026-12-27","2026-12-28","2026-12-29") and 1<=count(n)<=8 for k,n in starts.items()))
    c=v["coverage"];require(type(c) is dict and set(c)==_COVER_KEYS and type(c["cells"]) is list and len(c["cells"])<=24)
    states={}
    seen_cells=set()
    for row in c["cells"]:
        require(type(row) is dict and _current_cell(row["slice"]) and row["slice"] not in seen_cells and row["status"] in CELL_STATES)
        day=date.fromisoformat(row["slice"].split("-",1)[1][:10])
        closed=date.fromisoformat(v["closed_through"])
        require((row["status"] in ("NOT_DUE","REVIEW")) if day>closed else row["status"]!="NOT_DUE")
        seen_cells.add(row["slice"]);states[row["status"]]=states.get(row["status"],0)+1
    require(len(seen_cells) in (8,16,24))
    matrix={kind+"-2026-12-"+str(day)+"-"+region+suffix
            for day in range(27,27+len(seen_cells)//8) for region in SCOPE["regions"]
            for kind,suffix in (("PRIZ",""),("PRIZ","-epNotificationEZK2020"),("PRIZ","-epNotificationEOK2020"),("RI223",""))}
    require(seen_cells==matrix)
    require(type(c["states"]) is dict and all(type(n) is int for n in c["states"].values()) and states==c["states"])
    for n in ("verified_archives","pending_archives","documents","review_cells"):count(c[n])
    if c["rate_limit_until_utc"] is not None:utc(c["rate_limit_until_utc"])
    if c["oldest_incomplete"] is not None:
        require(type(c["oldest_incomplete"]) is str and c["oldest_incomplete"] in {
            row["slice"].split("-",1)[1] for row in c["cells"] if row["status"] not in ("VERIFIED","NOT_DUE")})
    return entry,output,{"publication_utc":published.isoformat(),"observed_at_utc":seen.isoformat(),"status":v["status"],
      "closed_through":v["closed_through"],"scope_first_day":SCOPE["first_day"],"scope_last_day":SCOPE["last_allowed_day"],
      "scope_regions":SCOPE["regions"],"current_plan_cell_states":states,"current_market_complete":False}


def _attempt(fd,ds,now,published):
    try:
        b,_=_leaf(fd,ds,"attempt-status.json");q=decode(b)
        require(type(q) is dict and set(q)=={"schema","observed_at_utc","status","current_market_complete"}
                and q["schema"]==ATTEMPT and q["status"] in ATTEMPTS and q["current_market_complete"] is False)
        t=utc(q["observed_at_utc"],now)
        return {"read_state":"OBSERVED","status":q["status"],"observed_at_utc":t.isoformat(),
                "relation":("AT_OR_AFTER_PUBLICATION" if t>=published else "BEFORE_PUBLICATION") if published is not None else None}
    except (OSError,ValueError,KeyError,TypeError,OverflowError,RecursionError):
        return {"read_state":"UNAVAILABLE","status":None,"observed_at_utc":None,"relation":None}


def read_shadow_export(home,now):
    """Exact pointer+journal+report+rows in one unchanged source read.
    Source may still be old historical archive scope, never daily market coverage.
    """
    home,fd,ds=_dir(home)
    try:
        raw,s=_leaf(fd,ds,"latest.json");v=decode(raw)
        entry,output,summary=_parse_pointer(v,home,now)
        journal,jfd,js=_dir(home/"journal"/entry)
        try:
            intent,_=_leaf(jfd,js,"intent.json");result,_=_leaf(jfd,js,"result.json")
            require(result==raw and sha(intent)==v["tick_intent_sha256"])
            require(decode(intent)=={"plan_sha256":v["plan_sha256"],"at_utc":v["tick_at_utc"]})
        finally:os.close(jfd)
        projection=read_active_export(output,v["report_sha256"],now)
        require(projection["source_shortlist_sha256"]==v["active_shortlist_sha256"]
              and utc(projection["observed_at_utc"],now)==utc(v["observed_at_utc"],now))
        # Producer includes the fixed four historical scopes plus exactly the
        # current plan cells whose day was closed at the tick. Future NOT_DUE
        # cells stay in the pointer coverage, not the archive report.
        closed=date.fromisoformat(v["closed_through"])
        expected=HISTORICAL|{c["slice"] for c in v["coverage"]["cells"]
                 if date.fromisoformat(c["slice"].split("-",1)[1][:10])<=closed}
        actual={c["slice"]:c["status"] for c in projection["source_cells"]}
        pointer_states={c["slice"]:c["status"] for c in v["coverage"]["cells"]}
        require(set(actual)==expected and all(actual[k]=="VERIFIED" for k in HISTORICAL)
             and all(actual[k]==pointer_states[k] for k in expected-HISTORICAL))
        require(_id(os.stat("latest.json",dir_fd=fd,follow_symlinks=False))==_id(s)
                and (home.lstat().st_dev,home.lstat().st_ino)==(ds.st_dev,ds.st_ino))
        a=_attempt(fd,ds,now,utc(v["publication_utc"],now))
        require(_id(os.stat("latest.json",dir_fd=fd,follow_symlinks=False))==_id(s))
        return {"projection":projection,"latest":summary,"attempt":a}
    finally:os.close(fd)
DISPLAY_SCHEMA="company.mc.dtr-shadow-display/1"


def _attempt_shape(a,now):
    require(type(a) is dict and set(a)=={"read_state","status","observed_at_utc","relation"})
    if a["read_state"]=="UNAVAILABLE":
        require(a["status"] is None and a["observed_at_utc"] is None and a["relation"] is None)
    else:
        require(a["read_state"]=="OBSERVED" and a["status"] in ATTEMPTS
                and a["relation"] in ("AT_OR_AFTER_PUBLICATION","BEFORE_PUBLICATION",None))
        utc(a["observed_at_utc"],now)
    return a


def validate_display(v,now):
    require(type(v) is dict and set(v)=={"schema","state","archive_observed_at_utc","archive_report_sha256","archive_shortlist_sha256",
        "last_publication_utc","last_attempt_observed_at_utc","last_attempt_status","latest","attempt","current_market_complete"}
        and v["schema"]==DISPLAY_SCHEMA and v["state"] in ("OBSERVED","UNAVAILABLE") and v["current_market_complete"] is False)
    at=v["archive_observed_at_utc"];rp=v["archive_report_sha256"];sp=v["archive_shortlist_sha256"]
    if at is None:require(rp is None and sp is None)
    else:utc(at,now);require(digest(rp) and digest(sp))
    pub=v["last_publication_utc"]
    if pub is not None:require(at is not None and utc(pub,now)>=utc(at,now))
    a=_attempt_shape(v["attempt"],now);water=v["last_attempt_observed_at_utc"]
    last_status=v["last_attempt_status"]
    if water is not None:utc(water,now);require(last_status in ATTEMPTS)
    else:require(last_status is None)
    if a["read_state"]=="OBSERVED":
        require(water is not None and utc(water,now)==utc(a["observed_at_utc"],now) and last_status==a["status"])
        relation=None if pub is None else "AT_OR_AFTER_PUBLICATION" if utc(a["observed_at_utc"],now)>=utc(pub,now) else "BEFORE_PUBLICATION"
        require(a["relation"]==relation)
    q=v["latest"]
    if v["state"]=="UNAVAILABLE":require(q is None)
    else:
        require(type(q) is dict and set(q)=={"publication_utc","observed_at_utc","status","closed_through","scope_first_day","scope_last_day","scope_regions",
              "current_plan_cell_states","current_market_complete"} and q["status"] in TERMINAL and q["current_market_complete"] is False)
        require(pub is not None and at is not None and utc(q["publication_utc"],now)==utc(pub,now)
             and utc(q["observed_at_utc"],now)==utc(at,now))
        require(q["scope_first_day"]==SCOPE["first_day"] and q["scope_last_day"]==SCOPE["last_allowed_day"] and q["scope_regions"]==SCOPE["regions"])
        require(type(q["closed_through"]) is str and date.fromisoformat(q["closed_through"])<=utc(pub,now).date())
        require(type(q["current_plan_cell_states"]) is dict and all(k in CELL_STATES and type(n) is int and 0<n<=24 for k,n in q["current_plan_cell_states"].items())
             and sum(q["current_plan_cell_states"].values()) in (8,16,24))
    return v


def validate_display_archive(status,archive,now):
    """Cross-bind typed status to the immutable admitted archive's actual cell states."""
    from tools.company_mc_dtr_active_shortlist import validate_projection
    v=validate_display(status,now)
    require((archive is None)==(v["archive_observed_at_utc"] is None))
    if archive is None:return v
    q=validate_projection(archive,now)
    require(q["source_report_sha256"]==v["archive_report_sha256"] and q["source_shortlist_sha256"]==v["archive_shortlist_sha256"]
          and utc(q["observed_at_utc"],now)==utc(v["archive_observed_at_utc"],now))
    if v["state"]=="UNAVAILABLE":return v
    latest=v["latest"];counts=latest["current_plan_cell_states"];total=sum(counts.values())
    closed=date.fromisoformat(latest["closed_through"])
    matrix={kind+"-2026-12-"+str(day)+"-"+region+suffix
            for day in range(27,27+total//8) for region in SCOPE["regions"]
            for kind,suffix in (("PRIZ",""),("PRIZ","-epNotificationEZK2020"),("PRIZ","-epNotificationEOK2020"),("RI223",""))}
    due={k for k in matrix if date.fromisoformat(k.split("-",1)[1][:10])<=closed}
    actual={c["slice"]:c["status"] for c in q["source_cells"]}
    require(set(actual)==HISTORICAL|due and all(actual[k]=="VERIFIED" for k in HISTORICAL))
    seen={}
    for k in due:
        state=actual[k];require(state in CELL_STATES and state!="NOT_DUE")
        seen[state]=seen.get(state,0)+1
    require(all(counts.get(k,0)>=n for k,n in seen.items()))
    remainder={k:n-seen.get(k,0) for k,n in counts.items() if n-seen.get(k,0)}
    require(set(remainder)<= {"NOT_DUE","REVIEW"} and sum(remainder.values())==total-len(due))
    return v


def read_attempt_only(home,now,published=None):
    """Attempt not proof of a successful sealed report."""
    try:
        _,fd,ds=_dir(home)
        try:return _attempt(fd,ds,now,published)
        finally:os.close(fd)
    except (OSError,ValueError,KeyError,TypeError,OverflowError,RecursionError):
        return {"read_state":"UNAVAILABLE","status":None,"observed_at_utc":None,"relation":None}


def select_display(home,previous_archive,previous_status,now):
    """Prefer sealed newest pointer only; retain previous dated archive on failure."""
    from tools.company_mc_dtr_active_shortlist import validate_projection
    if previous_archive is not None:validate_projection(previous_archive,now)
    old_pub=old_attempt=old_attempt_status=None
    if previous_status is not None:
        v=validate_display_archive(previous_status,previous_archive,now)
        old_pub=v["last_publication_utc"];old_attempt=v["last_attempt_observed_at_utc"];old_attempt_status=v["last_attempt_status"]
    archive=previous_archive
    try:
        got=read_shadow_export(home,now);new=got["projection"];latest=got["latest"]
        if archive is not None:
            a=utc(archive["observed_at_utc"],now);b=utc(new["observed_at_utc"],now)
            require(b>=a and (b!=a or (new==archive)))
        if old_pub is not None:require(utc(latest["publication_utc"],now)>=utc(old_pub,now))
        archive=new;pub=latest["publication_utc"];attempt=got["attempt"];state="OBSERVED"
    except (OSError,ValueError,KeyError,TypeError,OverflowError,RecursionError,AttributeError):
        latest=None;pub=old_pub;state="UNAVAILABLE"
        attempt=read_attempt_only(home,now,utc(pub,now) if pub is not None else None)
    if attempt["read_state"]=="OBSERVED":
        t=utc(attempt["observed_at_utc"],now)
        equal_conflict=(old_attempt is not None and t==utc(old_attempt,now)
             and attempt["status"]!=old_attempt_status)
        if old_attempt is not None and (t<utc(old_attempt,now) or equal_conflict):
            attempt={"read_state":"UNAVAILABLE","status":None,"observed_at_utc":None,"relation":None}
        else:old_attempt=t.isoformat();old_attempt_status=attempt["status"]
    status={"schema":DISPLAY_SCHEMA,"state":state,
        "archive_observed_at_utc":archive["observed_at_utc"] if archive is not None else None,
        "archive_report_sha256":archive["source_report_sha256"] if archive is not None else None,
        "archive_shortlist_sha256":archive["source_shortlist_sha256"] if archive is not None else None,
        "last_publication_utc":pub,"last_attempt_observed_at_utc":old_attempt,"last_attempt_status":old_attempt_status,
        "latest":latest,"attempt":attempt,"current_market_complete":False}
    return archive,validate_display_archive(status,archive,now)
