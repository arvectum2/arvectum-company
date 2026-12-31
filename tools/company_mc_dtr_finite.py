"""Read-only finite R3 producer evidence, never market/eligibility proof.
No collector imports, subprocess, network, database or writes.
"""
from collections import Counter
from datetime import datetime,timedelta,timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import hashlib,os,re,stat
from tools.company_mc_dtr_active_shortlist import canonical,count,decode,digest,parse_export,require,sha,utc
START=datetime(2026,12,31,tzinfo=timezone.utc)
END=datetime(2027,1,2,tzinfo=timezone.utc)
STAGE_PIN="b8bf652ebca58be121c6a29a11dbc45c1658a9dfbb4c12fa636c2846c9077c6e"
NATIVE_PIN="b390b0735a26c29dd2da5fff514bf0306049724e266a9b014867c806af3fec61"
ADMISSION_PIN="fa6fb59adfe8baa1a1fadbe316d21fb5dac224d797f2477851f5cf9d9163ae06"
SOURCE_PIN="d992f45317e6f29cbacfd3a74b6c204e437bf893373ccf0d30071994e8f7bf1c"
POLICY_PIN="d8bbe7bb885d01a4b8684c67e00feff07f5f05fa80dbdddd3ef30cd03ce1dbdf"
PLAN_PIN="a900930b834c5773314e6b8d04a1a443102f7d18e5dca6ad0fcc868783aee005"
R3_PIN="5604da508fd567a67ec6b35cbb91359cff8fda7d58273782f3a8b3dee9f4b90e"
PREDECESSOR="0c907d15bb4ae3688c0d26f04ae691623a29d9bad4be4369ce1f37b127557315"
ANCHOR_TICK="tick-2026-12-31T080009.563512+0000"
ANCHOR_PIN="adf9f5bcbc1cfe0db6b8bcf41917ce00824a35f9ab565e08aea07a9f66ed8cc9"
ANCHORS={"tick-2026-12-31T060010.736945+0000":"0e231f7684ea445bc3b460e8aef6f04b24b780c2e937372c8d601c744cef90b5","tick-2026-12-31T070040.852662+0000":"98fa422991ea586be00bd17d231602581ef3aba1d4256bf4060a764bd3739508",ANCHOR_TICK:ANCHOR_PIN}
SEED="PRIZ-2026-12-29-77"
SCOPE={"document_types":["epNotificationEF2020","epNotificationEZK2020","epNotificationEOK2020","purchaseNotice"],"first_day":"2026-12-29","last_allowed_day":"2026-12-30","max_listing_cells":16,"planned_cells_per_day":8,"regions":["77","78"],"vendor_cutoff_utc":"2027-01-02T00:00:00+00:00"}
CELLS={name for day in ('2026-12-29','2026-12-30') for region in ('77','78') for name in (
    f'PRIZ-{day}-{region}',f'PRIZ-{day}-{region}-epNotificationEZK2020',
    f'PRIZ-{day}-{region}-epNotificationEOK2020',f'RI223-{day}-{region}')}
TICK=re.compile(r"tick-\d{4}-\d{2}-\d{2}T\d{6}\.\d{6}\+0000")
ARCH=re.compile(r"archive-(\d{8})(\.intent|\.transfer\.json|\.json)")
MAX_TOTAL=32*1024*1024
def _id(s):
    return (s.st_dev,s.st_ino,s.st_uid,s.st_gid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
class Snapshot:
    def __init__(self):
        self.seen={};self.total=0
    def remember(self,p,s):
        state=_id(s);require(p not in self.seen or self.seen[p]==state);self.seen[p]=state
    def directory(self,p):
        p=Path(p);require(p.is_absolute() and p.resolve(strict=True)==p)
        s=p.lstat();require(stat.S_ISDIR(s.st_mode) and s.st_uid==os.geteuid() and stat.S_IMODE(s.st_mode)==0o700)
        self.remember(p,s);return s
    def names(self,p):
        self.directory(p);names=sorted(x.name for x in p.iterdir());require(len(names)<=20000);return names
    def read(self,p,cap=65536):
        p=Path(p);parent=self.directory(p.parent)
        d=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:
            require(_id(os.fstat(d))==_id(parent))
            f=os.open(p.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=d)
            try:
                s=os.fstat(f);require(stat.S_ISREG(s.st_mode) and s.st_uid==parent.st_uid and stat.S_IMODE(s.st_mode)==0o600 and s.st_nlink==1 and 0<=s.st_size<=cap and self.total+s.st_size<=MAX_TOTAL)
                raw=bytearray()
                while len(raw)<=cap:
                    b=os.read(f,min(cap+1-len(raw),65536))
                    if not b:break
                    raw.extend(b)
                require(len(raw)==s.st_size and _id(s)==_id(os.fstat(f))==_id(os.stat(p.name,dir_fd=d,follow_symlinks=False)))
                self.remember(p,s);self.total+=len(raw);return bytes(raw)
            finally:os.close(f)
        finally:os.close(d)
    def pinned(self,p,pin):
        b=self.read(p);require(sha(b)==pin);return decode(b)
    def stable(self):
        for p,identity in self.seen.items():require(p.resolve(strict=True)==p and _id(p.lstat())==identity)
def _dir_identity(p,s):
    return [str(p),s.st_dev,s.st_ino,s.st_uid,stat.S_IMODE(s.st_mode)]
def _bind(s,policy):
    require(type(policy) is dict and set(policy)=={"schema","stage_root","r3_root"} and policy["schema"]=="company.mc.dtr-finite-reader-policy/1")
    require(all(type(policy[k]) is str and len(policy[k])<1024 for k in ("stage_root","r3_root")))
    root=Path(policy["stage_root"]);repair=Path(policy["r3_root"]);s.directory(root);s.directory(repair)
    h=root/'home';q=root/'queues/queue';s.directory(root/'queues');hs=s.directory(h);qs=s.directory(q)
    m=s.pinned(root/'MANIFEST.json',STAGE_PIN);a=s.pinned(root/'NATIVE-ACTIVATION.json',NATIVE_PIN)
    p=s.pinned(h/'policy.json',POLICY_PIN);ad=s.pinned(h/'FINITE-GROUP-ADMISSION.json',ADMISSION_PIN)
    s.pinned(q/'plan.json',PLAN_PIN);r=s.pinned(repair/'ACTIVATE-RESULT.private.json',R3_PIN)
    require(m["source_manifest_sha256"]==SOURCE_PIN and m["approval_preview_sha256"]==ADMISSION_PIN and m["files"]["home/policy.json"]==POLICY_PIN
         and a["status"]=="PASS_REGISTERED_IDLE" and a["approval_sha256"]==ADMISSION_PIN and a["stage_sha256"]==STAGE_PIN
         and r["status"]=="INSTALLED_IDLE_NO_RUN" and r["candidate_sha256"]=="db792995fe7c660441ba1f811b58eb84b497d9ab64105c95c8bc0487f96dd8d1"
         and r["old_sha256"]==a["installed_plist_sha256"] and r["provider_calls"]==0 and r["manual_run"] is False)
    require(ad["home_identity"]==_dir_identity(h,hs) and p["finite_group"]["home_identity"]==_dir_identity(h,hs)
          and p["finite_group"]["queue_identity"]==_dir_identity(q,qs) and p["queue_root"]==str(q)
          and p["reports_root"]==str(h/'reports') and p["successor"]["latest_sha256"]==PREDECESSOR
          and ad["plan_sha256"]==PLAN_PIN and ad["policy_sha256"]==POLICY_PIN and ad["source_manifest_sha256"]==SOURCE_PIN)
    return h,q
def _coverage(v,now):
    require(v["schema"]=="tender.dtr-soap-owner-latest/1" and v["status"] in ("PASS","NO_WORK")
         and v["plan_sha256"]==PLAN_PIN and v["finite_group_admission_sha256"]==ADMISSION_PIN
         and v["finite_group_source_manifest_sha256"]==SOURCE_PIN and v["predecessor_latest_sha256"]==PREDECESSOR
         and v["scope"]==SCOPE and v["current_market_complete"] is False)
    t=utc(v["tick_at_utc"],now);o=utc(v["observed_at_utc"],now);p=utc(v["publication_utc"],now)
    # Exact producer closed_day(tick): when MSK reaches midnight first, the
    # UTC date still governs; on 1 January the civil closure advances even
    # though the independently admitted archive scope remains Dec 29–30.
    closed=(min(t.date(),t.astimezone(ZoneInfo("Europe/Moscow")).date())-timedelta(days=1)).isoformat()
    require(v["closed_through"]==closed and START<=t<END and t<=o<=p and count(v["daily_tick_used_utc"])<=48 and v["daily_tick_cap"]==48 and count(v["governor_cap"])<=2)
    c=v["coverage"];rows=c["cells"];require(type(rows) is list and len(rows)==16)
    by={}
    for r in rows:
        name=r["slice"];require(name in CELLS and name not in by)
        status=r["status"];require(status in ("VERIFIED","PENDING","MISSING"))
        numbers={k:count(r[k]) for k in ("listed","verified","pending","review","documents")}
        if status=="MISSING":require(not any(numbers.values()))
        else:
            require(numbers["review"]==0 and count(r["rejected_members"])==0 and count(r["distinct"])<=numbers["listed"]
                    and numbers["verified"]+numbers["pending"]==r["distinct"] and digest(r["receipt_chain_sha256"]))
            require((status=="VERIFIED")== (numbers["pending"]==0))
        by[name]=r
    require(set(by)==CELLS and c["states"]==dict(Counter(r["status"] for r in rows))
          and c["documents"]==sum(r["documents"] for r in rows) and c["verified_archives"]==sum(r["verified"] for r in rows)
          and c["pending_archives"]==sum(r["pending"] for r in rows))
    ledger=v["finite_group_ledger"];require(type(ledger) is dict and set(ledger)=={n for n,r in by.items() if r["status"]!="MISSING"} and all(digest(x) for x in ledger.values()))
    require(by[SEED]["status"]=="VERIFIED" and by[SEED]["verified"]==8 and by[SEED]["documents"]==789
          and by[SEED]["receipt_chain_sha256"]=="66ee069409a8600d0bbd4beebf74b1fc823e3c76fb656b95747da8526d92ca5c")
    return t,o,p,by
def _tick(s,h,name,now,pin=None):
    require(TICK.fullmatch(name) is not None)
    d=h/'journal'/name;s.directory(d)
    raw=s.read(d/'result.json');require(pin is None or sha(raw)==pin)
    v=decode(raw);ir=s.read(d/'intent.json');i=decode(ir)
    require(set(i)=={"at_utc","plan_sha256"} and i["plan_sha256"]==PLAN_PIN and v["tick_intent_sha256"]==sha(ir) and v["tick_at_utc"]==i["at_utc"])
    t,o,p,by=_coverage(v,now);require(name=="tick-"+t.isoformat(timespec="microseconds").replace(":",""))
    report=h/'reports'/("report-"+name);require(v["report_dir"]==str(report));s.directory(report)
    rb=s.read(report/'REPORT.json',4*1024*1024);lb=s.read(report/'active-shortlist.jsonl',8*1024*1024)
    require(sha(rb)==v["report_sha256"] and sha(lb)==v["active_shortlist_sha256"])
    export=parse_export(rb,lb,v["report_sha256"],now)
    require(utc(export["observed_at_utc"],now)==o)
    cells={x["slice"]:x["status"] for x in export["source_cells"]}
    require(all(cells.get(n)==r["status"] for n,r in by.items()))
    return raw,v,t,o,p,by,export
def _verify_store(s,q,v,by):
    store=q/'store';s.directory(store);root=store/'cells';blobs=store/'blobs';s.directory(blobs)
    require(set(s.names(root))==set(v["finite_group_ledger"]))
    for name,r in by.items():
        if r["status"]=="MISSING":continue
        d=root/name;names=s.names(d);files={};raw={}
        for f in names:
            require(f in ("intent.json","listing-v2.json","listing.sealed","complete-v2.json") or ARCH.fullmatch(f) is not None)
            b=s.read(d/f,1024*1024 if f=="listing.sealed" else 65536);raw[f]=b
            files[f]={"size":len(b),"sha256":sha(b)}
        require(sha(canonical(files))==v["finite_group_ledger"][name])
        intent=decode(raw["intent.json"]);listing=decode(raw["listing-v2.json"]);ls=sha(raw["listing-v2.json"])
        require(intent["slice"]==name and set(intent)=={"slice","attempt_utc"} and listing["schema"]==2
               and listing["intent_sha256"]==sha(raw["intent.json"]) and listing["sealed_sha256"]==sha(raw["listing.sealed"])
               and listing["listed_count"]==r["listed"] and listing["distinct_count"]==r["distinct"])
        idx={int(ARCH.fullmatch(f)[1]) for f in names if ARCH.fullmatch(f)}
        require(all(1<=i<=r["distinct"] for i in idx))
        chain=hashlib.sha256();docs=0;verified=0;urls=set()
        for i in sorted(idx):
            pre=f"archive-{i:08d}";expected=decode(raw[pre+".intent"])
            require(set(expected)=={"index","listing_sha256","url_sha256"} and expected["index"]==i and expected["listing_sha256"]==ls and digest(expected["url_sha256"]) and expected["url_sha256"] not in urls)
            urls.add(expected["url_sha256"])
            transfer=decode(raw[pre+".transfer.json"]);e=decode(raw[pre+".json"])
            require(set(transfer)==set(expected)|{"archive_sha256"} and all(transfer[k]==val for k,val in expected.items())
                 and digest(transfer["archive_sha256"]) and set(e)==set(transfer)|{"xml_documents_inspected","rejected_members","rejection_chain_sha256"}
                 and all(e[k]==val for k,val in transfer.items()) and count(e["rejected_members"])==0
                 and digest(e["rejection_chain_sha256"]) and count(e["xml_documents_inspected"])>0)
            blob=blobs/e["archive_sha256"];bs=blob.lstat()
            require(blob.resolve(strict=True)==blob and stat.S_ISREG(bs.st_mode) and bs.st_uid==os.geteuid()
                    and stat.S_IMODE(bs.st_mode)==0o600 and bs.st_nlink==1 and bs.st_size>0)
            s.remember(blob,bs) # producer receipt, not a fresh content rehash
            chain.update(canonical(e));docs+=e["xml_documents_inspected"];verified+=1
        require(verified==r["verified"] and docs==r["documents"] and chain.hexdigest()==r["receipt_chain_sha256"])
        if r["status"]=="VERIFIED":
            complete=decode(raw["complete-v2.json"]);require(complete=={"schema":1,"intent_sha256":sha(raw["intent.json"]),"listing_sha256":ls,"listed_count":r["listed"],"archive_count":r["distinct"],"documents":docs,"receipt_chain_sha256":chain.hexdigest()})
        else:require("complete-v2.json" not in raw)
def _projection(row,state):
    _,v,_,o,_,by,export=row
    return {"state":state,"observed_at_utc":o.isoformat(),"coverage":{"verified":sum(r["status"]=="VERIFIED" for r in by.values()),"pending":sum(r["status"]=="PENDING" for r in by.values()),"missing":sum(r["status"]=="MISSING" for r in by.values()),"documents":v["coverage"]["documents"]},"archive":export}
def _attempt_state(status,last,now,hnames):
    require(type(status) is dict and set(status)=={"schema","observed_at_utc","status","current_market_complete"}
            and status["schema"]=="tender.dtr-soap-shadow-attempt/1" and status["current_market_complete"] is False
            and type(status["status"]) is str and re.fullmatch("[A-Z_]{2,64}",status["status"]))
    ts=utc(status["observed_at_utc"],now)
    # A receipt from another attempt, or from before terminal publication,
    # cannot corroborate that terminal as the latest successful attempt.
    return "OBSERVED" if (now<END and "HOLD" not in hnames and "STOP" not in hnames
        and status["status"] in ("PASS","NO_WORK") and status["status"]==last[1]["status"]
        and last[4]<=ts and now-last[3]<=timedelta(minutes=45)
        and now-ts<=timedelta(minutes=45)) else "DATED_ONLY"
_ERRORS=(OSError,ValueError,TypeError,KeyError,OverflowError,RecursionError,AttributeError)
def read_finite(policy,now):
    """Read only the approved producer. A known dated anchor never becomes live."""
    try:
        s=Snapshot();h,q=_bind(s,policy);s.directory(h/'journal');s.directory(h/'reports')
        anchor=_tick(s,h,ANCHOR_TICK,now,ANCHOR_PIN);s.stable()
    except _ERRORS:return {"state":"UNAVAILABLE"}
    fallback=_projection(anchor,"DATED_ONLY")
    try:
        s=Snapshot();h,q=_bind(s,policy);s.directory(h/'reports')
        names=s.names(h/'journal');require(names[:len(ANCHORS)]==sorted(ANCHORS) and len(ANCHORS)<=len(names)<=96)
        last=None;last_verified={};old_started=set();prior_counts={};seen_day={}
        for name in names:
            row=_tick(s,h,name,now,ANCHORS.get(name))
            raw,v,t,o,p,by,export=row
            require(last is None or (t-last[2]>=timedelta(minutes=30) and last[4]<=t))
            day=t.date();seen_day[day]=seen_day.get(day,0)+1;require(seen_day[day]<=48)
            started=set(v["finite_group_ledger"]);require(old_started<=started)
            require(all(by[k]["listed"]==listed and by[k]["verified"]>=verified and by[k]["documents"]>=docs for k,(listed,verified,docs) in prior_counts.items()))
            prior_counts={k:(by[k]["listed"],by[k]["verified"],by[k]["documents"]) for k in started}
            require(all(by[k]==old and v["finite_group_ledger"][k]==pin for k,(old,pin) in last_verified.items()))
            last_verified={k:(r,v["finite_group_ledger"][k]) for k,r in by.items() if r["status"]=="VERIFIED"}
            old_started=started;last=row
        require(s.read(h/'latest.json')==last[0])
        _verify_store(s,q,last[1],last[5])
        status=decode(s.read(h/'attempt-status.json'))
        state=_attempt_state(status,last,now,s.names(h))
        s.stable()
        return _projection(last,state)
    except _ERRORS:return fallback
