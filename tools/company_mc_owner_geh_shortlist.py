"""Private-only read projection of an independently admitted commercial report.

The admission pin is supplied by the trusted operator/source reader, not the
report itself. Projection neither reads DB nor establishes live eligibility.
"""
from datetime import datetime,timedelta,timezone
import hashlib,json,re

SCHEMA="company.mc.geh-shortlist/1"
CAPTURE={"verified_hash_and_database_replay","verified_hash_and_recovered_database_replay"}
RECOVERED="verified_hash_and_recovered_database_replay"
COUNTS={"pages","captured","accepted","review","actually_inserted","matching_unexpired","new_relevant","already_known_relevant"}
RECOVERY={"original_attempt_status","recovery_state_sha256","recovery_plan_sha256","recovery_completed_at_utc"}
FIELDS={"external_id","title","buyer_as_published","organizer_as_published","price_as_published",
        "procurement_number_as_published","deadline_utc","observed_at_utc","first_party_source_url","source_sha256","evidence_status"}
ROOT={"schema","run_id","receipt_sha256","report_sha256","generated_at_utc","completed_at_utc","capture_status",
      "counts","recovery","rows","source_only","market_complete","eligibility_verified","publication_state"}
AGE=timedelta(hours=36)

def req(ok):
    if not ok:raise ValueError("GEH shortlist not admitted")

def digest(x):return type(x) is str and re.fullmatch(r"[a-f0-9]{64}",x) is not None

def utc(raw):
    req(type(raw) is str and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|\+00:00)",raw) is not None)
    return datetime.fromisoformat(raw).astimezone(timezone.utc)

def text(x,n=2048,optional=False):
    if optional and x is None:return
    req(type(x) is str and 0<len(x.encode("utf-8"))<=n and x.strip()==x and x.isprintable())

def count(v):
    req(type(v) is int and 0<=v<=1_000_000)
    return v

def check_counts(c):
    req(type(c) is dict and set(c)==COUNTS)
    for v in c.values():count(v)
    req(0<c["pages"]<=25 and c["captured"]==c["accepted"]+c["review"]
        and c["actually_inserted"]<=c["accepted"] and c["matching_unexpired"]<=c["accepted"]
        and c["new_relevant"]<=c["actually_inserted"]
        and c["new_relevant"]+c["already_known_relevant"]==c["matching_unexpired"])

def valid_row(row,generated,now):
    req(type(row) is dict and set(row)==FIELDS)
    rid=row["external_id"]
    req(type(rid) is str and re.fullmatch(r"(etp|price_request):[1-9][0-9]{0,18}",rid) is not None)
    kind,num=rid.split(":")
    req(row["evidence_status"]==("PUBLIC_LIST_CARD_RECHECK" if kind=="etp" else "MARKET_RESEARCH_ONLY"))
    url=row["first_party_source_url"]
    # Exact host, source family and numeric identity; no userinfo/query/fragment/redirect.
    req(type(url) is str and len(url)<=4096 and re.fullmatch(r"https://etpgpb\.ru/procedures/"+kind+"/"+num+r"(?:-[a-z0-9-]+)?/",url) is not None)
    text(row["title"],4096)
    for k in ("buyer_as_published","organizer_as_published","price_as_published","procurement_number_as_published"):text(row[k],optional=True)
    req(digest(row["source_sha256"]))
    observed=utc(row["observed_at_utc"]);deadline=utc(row["deadline_utc"])
    req(generated-AGE<=observed<=min(now,generated+timedelta(minutes=5)) and deadline>generated)
    return row

def validate_geh_shortlist(v,now):
    req(type(now) is datetime and now.utcoffset() is not None)
    now=now.astimezone(timezone.utc)
    req(type(v) is dict and set(v)==ROOT and v["schema"]==SCHEMA
        and v["source_only"] is True and v["market_complete"] is False and v["eligibility_verified"] is False
        and digest(v["receipt_sha256"]) and digest(v["report_sha256"])
        and type(v["run_id"]) is str and re.fullmatch(r"\d{8}T\d{12}Z",v["run_id"]) is not None
        and v["capture_status"] in CAPTURE and v["publication_state"] in ("ADMITTED","UNAVAILABLE_AFTER_ADMISSION"))
    generated=utc(v["generated_at_utc"]);completed=utc(v["completed_at_utc"])
    req(generated<=completed<=now and generated.strftime("%Y%m%dT%H%M%S%fZ")==v["run_id"])
    check_counts(v["counts"])
    recovery=v["recovery"]
    if v["capture_status"]==RECOVERED:
        req(type(recovery) is dict and set(recovery)==RECOVERY and recovery["original_attempt_status"]=="blocked"
            and digest(recovery["recovery_state_sha256"]) and digest(recovery["recovery_plan_sha256"])
            and utc(recovery["recovery_completed_at_utc"])<=generated)
    else:req(recovery is None)
    rows=v["rows"];req(type(rows) is list and len(rows)==min(14,v["counts"]["matching_unexpired"]))
    ids=set()
    for row in rows:
        valid_row(row,generated,now);rid=row["external_id"];req(rid not in ids);ids.add(rid)
        if recovery is not None:req(utc(row["observed_at_utc"])<=utc(recovery["recovery_completed_at_utc"]))
    return v

def _json(raw):
    req(type(raw) is bytes and 0<len(raw)<=2_000_000)
    def pairs(xs):
        out={}
        for k,v in xs:req(k not in out);out[k]=v
        return out
    def reject(_):raise ValueError("invalid JSON constant")
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=reject)

def project_geh_shortlist(receipt_raw,report_raw,expected_receipt_sha256,now):
    """Bind exactly admitted receipt to report bytes; never infer from SIBUR."""
    req(digest(expected_receipt_sha256) and type(receipt_raw) is bytes
        and hashlib.sha256(receipt_raw).hexdigest()==expected_receipt_sha256)
    receipt=_json(receipt_raw);report=_json(report_raw)
    req(type(receipt) is dict and receipt.get("status")=="completed"
        and receipt.get("production_database_modified") is False
        and receipt.get("external_submissions_sent") is False
        and receipt.get("report_json_sha256")==hashlib.sha256(report_raw).hexdigest())
    req(type(report) is dict and report.get("schema")=="arvectum_commercial_watch_v1"
        and report.get("scope")=="read_only_first_party_observations_not_live_eligibility"
        and report.get("production_database_modified") is False and report.get("submissions_sent") is False)
    geh=report["geh"];req(type(geh) is dict and set(geh)=={"summary","candidates"})
    summary=geh["summary"];status=summary["capture_status"]
    req(status in CAPTURE and set(summary)==COUNTS|{"capture_status"}|(RECOVERY if status==RECOVERED else set()))
    counts={k:summary[k] for k in COUNTS};req(receipt["geh_relevant"]==counts["matching_unexpired"])
    recovery={k:summary[k] for k in RECOVERY} if status==RECOVERED else None
    shas=receipt["source_sha256"]
    required={"gpb-geh-section-receipts.json","verified-active-plan.json","state.json","receipts.json","normalized.json"}
    req(type(shas) is dict and required<=set(shas) and all(digest(x) for x in shas.values()))
    if recovery is not None:
        req(digest(shas.get("original_guarded_state.json"))
            and shas["state.json"]==shas["recovery_state.json"]==recovery["recovery_state_sha256"]
            and shas["original_guarded_state.json"]!=shas["state.json"]
            and shas["recovery_plan_sha256"]==recovery["recovery_plan_sha256"])
    signatures=receipt["shortlist_signature"];req(type(signatures) is dict)
    rows=[];expected={}
    req(type(geh["candidates"]) is list and len(geh["candidates"])<=14)
    for row in geh["candidates"]:
        req(type(row) is dict and row["source"]=="GEH" and FIELDS<=set(row))
        out={k:row[k] for k in FIELDS};rows.append(out)
        key="geh:"+out["external_id"];req(key not in expected)
        expected[key]={k:out[k] for k in ("deadline_utc","title","price_as_published")}
    req({k:v for k,v in signatures.items() if k.startswith("geh:")}==expected)
    return validate_geh_shortlist({"schema":SCHEMA,"run_id":receipt["run_id"],"receipt_sha256":expected_receipt_sha256,
        "report_sha256":receipt["report_json_sha256"],"generated_at_utc":report["generated_for_utc"],
        "completed_at_utc":receipt["completed_at"],"capture_status":status,"counts":counts,"recovery":recovery,"rows":rows,
        "source_only":True,"market_complete":False,"eligibility_verified":False,"publication_state":"ADMITTED"},now)
