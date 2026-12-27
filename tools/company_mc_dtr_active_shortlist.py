"""Read only an independently admitted immutable DTR archive export. No EIS/DB calls."""
from datetime import datetime,timedelta,timezone
from decimal import Decimal,InvalidOperation
from pathlib import Path
import hashlib,json,os,re,stat

PROFILE_LAWS={"arvectum-it":"44fz","arvectum-it-223":"223fz"}
CEILINGS={p:"2000000" for p in PROFILE_LAWS}
FLAGS=("current_market_complete","eligibility_verified","live_status_verified","cancellation_scope_verified")
ROW_KEYS={"state","profile","law","registry_number","title","buyer","published_utc","deadline_utc","price_rub","official_url","official_live_status","eligibility","revision","notice_sha256","filter_result","procedure_type_state","review_reasons"}
REASONS={"METHOD_UNCONFIRMED","PUBLICATION_UNCONFIRMED","BUYER_UNCONFIRMED","DEADLINE_UNCONFIRMED","DEADLINE_CHRONOLOGY_UNCONFIRMED","PRICE_UNCONFIRMED","OFFICIAL_LINK_UNCONFIRMED"}
COVER_KEYS={"law","state","planned_cells","verified_cells","revision_holds","rejected_members","scope_sha256","counts","current_market_complete","cancellation_scope_verified"}
CAP=8*1024*1024 # fail closed, never a silent shortlist truncation
SCHEMA="company.mc.dtr-active-shortlist/1"


def require(ok):
    if not ok:raise ValueError("unverified DTR active export")


def sha(b):return hashlib.sha256(b).hexdigest()


def digest(x):return type(x) is str and re.fullmatch("[a-f0-9]{64}",x) is not None


def canonical(x):return (json.dumps(x,sort_keys=True,separators=(",",":"))+"\n").encode()


def unique(pairs):
    out={}
    for k,v in pairs:
        require(k not in out);out[k]=v
    return out


def bad(_):raise ValueError("nonfinite export")


def decode(raw):
    require(type(raw) is bytes and 0<len(raw)<=CAP)
    return json.loads(raw,object_pairs_hook=unique,parse_constant=bad)


def count(x):
    require(type(x) is int and 0<=x<=1000000);return x


def utc(x,now=None):
    require(type(x) is str and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|\+00:00)",x))
    t=datetime.fromisoformat(x);require(t.utcoffset()==timedelta(0) and (now is None or t<=now));return t


def text(x,n=2048):
    require(type(x) is str and 0<len(x.encode())<=n and x.strip()==x and x.isprintable());return x


def slice_law(x):
    require(type(x) is str)
    m=re.fullmatch(r"(PRIZ|RI223)-([0-9]{4}-[0-9]{2}-[0-9]{2})-([0-9]{2})(?:-(epNotificationEZK2020|epNotificationEOK2020|epNotificationEF2020|purchaseNotice))?",x)
    require(m is not None);datetime.strptime(m[2],"%Y-%m-%d")
    require((m[1]=="PRIZ" and m[4]!="purchaseNotice") or (m[1]=="RI223" and m[4] is None))
    return "44fz" if m[1]=="PRIZ" else "223fz"


def validate_projection(v,now):
    require(type(now) is datetime and now.utcoffset() is not None)
    now=now.astimezone(timezone.utc)
    require(type(v) is dict and set(v)=={"schema","source","source_report_sha256","source_shortlist_sha256","observed_at_utc","max_price_rub_by_profile","profile_coverage","source_cells","observed_counts","rows",*FLAGS}
            and v["schema"]==SCHEMA and v["source"]=="VERIFIED_EIS_ARCHIVE_SOURCE")
    require(all(v[k] is False for k in FLAGS) and digest(v["source_report_sha256"]) and digest(v["source_shortlist_sha256"])
            and v["max_price_rub_by_profile"]==CEILINGS)
    observed=utc(v["observed_at_utc"],now)
    coverage=v["profile_coverage"]
    require(type(coverage) is dict and set(coverage)=={"schema","current_market_complete","observed_at_utc","profiles"}
            and coverage["schema"]=="tender.dtr-soap-profile-coverage/1" and coverage["current_market_complete"] is False
            and utc(coverage["observed_at_utc"],now)==observed)
    profiles=coverage["profiles"];require(type(profiles) is dict and set(profiles)==set(PROFILE_LAWS))
    cells=v["source_cells"];require(type(cells) is list and len(cells)<=10000)
    by={law:[] for law in PROFILE_LAWS.values()};ids=set()
    for c in cells:
        require(type(c) is dict and set(c)=={"slice","status"} and c["slice"] not in ids)
        law=slice_law(c["slice"]);ids.add(c["slice"])
        require(type(c["status"]) is str and re.fullmatch("[A-Z_]{2,40}",c["status"]))
        by[law].append(c)
    counters=v["observed_counts"];require(type(counters) is dict and set(counters)==set(PROFILE_LAWS))
    for p,law in PROFILE_LAWS.items():
        c=profiles[p];require(type(c) is dict and set(c)==COVER_KEYS and c["law"]==law and c["current_market_complete"] is False and c["cancellation_scope_verified"] is False)
        plan=count(c["planned_cells"]);verified=count(c["verified_cells"]);holds=count(c["revision_holds"]);rejects=count(c["rejected_members"])
        require(plan==len(by[law]) and verified==sum(r["status"]=="VERIFIED" for r in by[law]) and digest(c["scope_sha256"]) and sha(canonical(by[law]))==c["scope_sha256"])
        expected="OBSERVED_SCOPE_ONLY" if plan and verified==plan and not holds and not rejects else "INCOMPLETE_SCOPE" if plan else "UNOBSERVED"
        require(c["state"]==expected)
        if expected=="OBSERVED_SCOPE_ONLY":
            n=c["counts"];require(type(n) is dict and set(n)=={"screened","in","out"} and count(n["screened"])==count(n["in"])+count(n["out"]))
        else:require(c["counts"] is None)
        counts=counters[p];require(type(counts) is dict and set(counts)=={"observed","needs_review"})
        require(sum(map(count,counts.values()))<=1000000)
    rows=v["rows"];require(type(rows) is list and len(rows)<=1000000)
    actual={p:{"observed":0,"needs_review":0} for p in PROFILE_LAWS};unique_rows=set()
    for r in rows:
        require(type(r) is dict and set(r)==ROW_KEYS and r["profile"] in PROFILE_LAWS and r["law"]==PROFILE_LAWS[r["profile"]])
        profile,law,reg=r["profile"],r["law"],r["registry_number"]
        require(type(reg) is str and re.fullmatch("[0-9]{%d}"%(19 if law=="44fz" else 11),reg)
                and (profile,reg) not in unique_rows and by[law] and any(c["status"]=="VERIFIED" for c in by[law]))
        unique_rows.add((profile,reg));text(r["title"])
        require(r["state"] in ("OBSERVED_CANDIDATE","NEEDS_REVIEW") and r["official_live_status"]==r["eligibility"]=="UNVERIFIED"
                and r["filter_result"]=="IN" and r["procedure_type_state"] in ("COMPETITIVE","UNVERIFIED")
                and type(r["revision"]) is int and r["revision"]>=1 and digest(r["notice_sha256"]))
        issues=r["review_reasons"];require(type(issues) is list and all(type(x) is str for x in issues) and len(issues)==len(set(issues)) and set(issues)<=REASONS)
        require((r["state"]=="OBSERVED_CANDIDATE")==(not issues))
        expected=set()
        if r["procedure_type_state"]=="UNVERIFIED":expected.add("METHOD_UNCONFIRMED")
        if r["buyer"] is None:expected.add("BUYER_UNCONFIRMED")
        else:text(r["buyer"])
        published=r["published_utc"];deadline=r["deadline_utc"]
        if published is None:expected.add("PUBLICATION_UNCONFIRMED")
        else:published=utc(published,observed)
        if deadline is None:
            if "DEADLINE_CHRONOLOGY_UNCONFIRMED" in issues:expected.add("DEADLINE_CHRONOLOGY_UNCONFIRMED");require(published is not None)
            else:expected.add("DEADLINE_UNCONFIRMED")
        else:
            deadline=utc(deadline);require(deadline>observed and (published is None or deadline>published))
        price=r["price_rub"]
        if price is None:expected.add("PRICE_UNCONFIRMED")
        else:
            require(type(price) is str and re.fullmatch("[0-9]{1,12}(?:\\.[0-9]{1,6})?",price))
            require(Decimal(0)<Decimal(price)<=Decimal(CEILINGS[profile]))
        url=r["official_url"]
        if url is None:expected.add("OFFICIAL_LINK_UNCONFIRMED")
        else:
            route=r"/epz/order/notice/(?:ea20|zk20|ok20)/view/common-info\.html" if law=="44fz" else r"/223/purchase/public/purchase/info/common-info\.html"
            require(type(url) is str and re.fullmatch(r"https://zakupki\.gov\.ru"+route+r"\?regNumber="+reg,url))
        require(set(issues)==expected)
        actual[profile]["observed" if r["state"]=="OBSERVED_CANDIDATE" else "needs_review"]+=1
    require(actual==counters and sha(b"".join(canonical(r) for r in rows))==v["source_shortlist_sha256"])
    for p,n in counters.items():
        c=profiles[p]
        if c["counts"] is not None:require(sum(n.values())<=c["counts"]["in"])
    return v

def parse_export(report_raw,rows_raw,report_pin,now):
    """Bind exact raw report and JSONL. Correct price-policy revision mandatory."""
    require(digest(report_pin) and sha(report_raw)==report_pin and type(rows_raw) is bytes and len(rows_raw)<=CAP)
    report=decode(report_raw)
    require(type(report) is dict and set(report)=={"status","current_market_complete","cancellation_scope_verified","cells","documents","selected","revision_holds","rejected_members","profiles","profile_coverage","screened_sha256","active_shortlist"}
            and report["status"] in ("OBSERVED_SCOPE_SCREENED","PARTIAL_OR_REVIEW")
            and report["current_market_complete"] is report["cancellation_scope_verified"] is False
            and digest(report["screened_sha256"]) and count(report["selected"])<=count(report["documents"]))
    active=report["active_shortlist"]
    require(type(active) is dict and set(active)=={"schema","sha256","observed_at_utc","retention","observed_counts","max_price_rub_by_profile",*FLAGS}
            and active["schema"]=="tender.dtr-soap-active-shortlist/1" and all(active[k] is False for k in FLAGS)
            and active["retention"]=="SOURCE_HISTORICAL_CELLS_IN_SCOPE_UNTIL_DEADLINE"
            and digest(active["sha256"]) and sha(rows_raw)==active["sha256"] and active["max_price_rub_by_profile"]==CEILINGS)
    if rows_raw:require(rows_raw.endswith(b"\n"))
    rows=[decode(line) for line in rows_raw.splitlines()]
    require(all(type(c) is dict and {"slice","status"}<=set(c) for c in report["cells"]))
    v={"schema":SCHEMA,"source":"VERIFIED_EIS_ARCHIVE_SOURCE","source_report_sha256":report_pin,
       "source_shortlist_sha256":active["sha256"],"observed_at_utc":active["observed_at_utc"],
       "max_price_rub_by_profile":active["max_price_rub_by_profile"],"profile_coverage":report["profile_coverage"],
       "source_cells":[{k:c[k] for k in ("slice","status")} for c in report["cells"]],
       "observed_counts":active["observed_counts"],"rows":rows,**{k:False for k in FLAGS}}
    validate_projection(v,now)
    coverage=v["profile_coverage"]["profiles"]
    require(count(report["revision_holds"])==sum(c["revision_holds"] for c in coverage.values())
            and count(report["rejected_members"])==sum(c["rejected_members"] for c in coverage.values()))
    require((report["status"]=="OBSERVED_SCOPE_SCREENED")==(
            all(c["status"]=="VERIFIED" for c in v["source_cells"]) and not report["revision_holds"] and not report["rejected_members"]))
    require(type(report["profiles"]) is dict and set(report["profiles"])==set(PROFILE_LAWS))
    for p,c in coverage.items():
        nested=report["profiles"][p]
        require(type(nested) is dict and set(nested)=={"screened","in","out"} and count(nested["screened"])==count(nested["in"])+count(nested["out"]))
        if c["counts"] is not None:require(nested==c["counts"])
        require(sum(v["observed_counts"][p].values())<=nested["in"])
    return v


def _id(s):
    return (s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)


def read_active_export(directory,report_pin,now):
    """Exact private report+rows from admitted producer; never search alternative files."""
    p=Path(directory);require(p.is_absolute() and p.resolve(strict=True)==p)
    d=os.open(p,os.O_DIRECTORY|os.O_NOFOLLOW|os.O_RDONLY)
    try:
        parent=os.fstat(d);require(parent.st_uid==os.geteuid() and stat.S_IMODE(parent.st_mode)==0o700)
        def leaf(name):
            f=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=d)
            try:
                s=os.fstat(f);require(stat.S_ISREG(s.st_mode) and s.st_uid==parent.st_uid and s.st_nlink==1
                          and stat.S_IMODE(s.st_mode)==0o600 and s.st_size<=CAP)
                b=bytearray()
                while len(b)<=CAP:
                    q=os.read(f,min(65536,CAP+1-len(b)))
                    if not q:break
                    b.extend(q)
                require(len(b)==s.st_size and _id(os.fstat(f))==_id(s) and _id(os.stat(name,dir_fd=d,follow_symlinks=False))==_id(s))
                return bytes(b),s
            finally:os.close(f)
        report,rs=leaf("REPORT.json");rows,ls=leaf("active-shortlist.jsonl")
        require(_id(os.stat("REPORT.json",dir_fd=d,follow_symlinks=False))==_id(rs)
                and _id(os.stat("active-shortlist.jsonl",dir_fd=d,follow_symlinks=False))==_id(ls))
        require((p.lstat().st_dev,p.lstat().st_ino)==(parent.st_dev,parent.st_ino))
        return parse_export(report,rows,report_pin,now)
    finally:os.close(d)
