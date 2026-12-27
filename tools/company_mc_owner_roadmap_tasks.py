"""Dated AMC task-board projection, not authority, acceptance or live readiness."""
from collections import Counter
from datetime import datetime,timedelta
import hashlib,json,re
from tools.company_mc_native_dependency_chain import review_supplied_board
from tools.native_spec_inventory import task_marker_observations,task_dependency_observations

SCHEMA="company.mc.owner-roadmap-tasks/1"
SOURCE_SCHEMA="company.mc.local-roadmap-source-observation/1"
PREFIX="specs/001-mission-control-roadmap-traceability/"
BOARD_PATH=PREFIX+"tasks.md"
LEDGER_PATH=PREFIX+"traceability.json"
TASK_IDS={f"MC-T{i:03d}" for i in range(1,22)}
REQ_IDS={f"MC-R{i:03d}" for i in range(1,15)}
MILESTONES={"inventory","briefs","controls","queues","projection","cadence"}
STATES={"open","in_progress","implemented","blocked","waiting_external","deferred","verified","cancelled","superseded"}
ROW=re.compile(r"^- \[([ xX])\] (MC-T\d{3}) \[([a-z_]+)\] (.+) Requirements: (MC-R\d{3}(?:, MC-R\d{3})*)\. Dependencies: (none|MC-T\d{3}(?:, MC-T\d{3})*)\.$")
MAX_BYTES=1024*1024


def require(ok,msg):
    if not ok:raise ValueError(msg)


def sha(b):return hashlib.sha256(b).hexdigest()


def unique(pairs):
    out={}
    for k,v in pairs:
        require(k not in out,"duplicate ledger field");out[k]=v
    return out


def nonfinite(_):raise ValueError("nonfinite ledger")


def _pin(x,n):return type(x) is str and re.fullmatch(f"[a-f0-9]{{{n}}}",x) is not None


def _time(value,now):
    require(type(now) is datetime and now.utcoffset() is not None and type(value) is str and value.endswith(("Z","+00:00")),"explicit observation time")
    t=datetime.fromisoformat(value);require(t.utcoffset()==timedelta(0) and t<=now,"source observation time")
    return t


def _text(x):return type(x) is str and 0<len(x.encode())<=4096 and x==x.strip() and x.isprintable()


def _ids(xs,allowed,*,nonempty=False):
    require(type(xs) is list and all(type(x) is str and x in allowed for x in xs) and len(xs)==len(set(xs)) and (not nonempty or bool(xs)),"ledger identity list")
    return xs


def source_receipt(board_raw,ledger_raw,receipt,now):
    """Bind exact bytes and independently held caller observation, not remote provenance."""
    require(type(board_raw) is bytes and 0<len(board_raw)<=MAX_BYTES and type(ledger_raw) is bytes and 0<len(ledger_raw)<=MAX_BYTES,"source bounds")
    require(type(receipt) is dict and set(receipt)=={"schema","scope","revision","board_path","board_sha256","ledger_path","ledger_sha256","observed_at_utc"}
            and receipt["schema"]==SOURCE_SCHEMA and receipt["scope"]=="SUPPLIED_LOCAL_MAIN_OBSERVATION" and _pin(receipt["revision"],40)
            and receipt["board_path"]==BOARD_PATH and receipt["ledger_path"]==LEDGER_PATH and _pin(receipt["board_sha256"],64) and _pin(receipt["ledger_sha256"],64)
            and sha(board_raw)==receipt["board_sha256"] and sha(ledger_raw)==receipt["ledger_sha256"],"source receipt identity or digest")
    _time(receipt["observed_at_utc"],now)


def _index(rows,expected):
    require(type(rows) is list and len(rows)==len(expected),"registered source scope")
    indexed={}
    for row in rows:
        require(type(row) is dict and type(row.get("id")) is str and row["id"] in expected and row["id"] not in indexed,"duplicate or missing source identity")
        indexed[row["id"]]=row
    require(set(indexed)==expected,"source scope drift")
    return indexed


def build_roadmap_tasks(board_raw,ledger_raw,receipt,now):
    """Cross-check exact AMC board/ledger and existing native dependency parser.

    Checked markers or declared ledger states cannot yield accepted work,
    actual ready/blocked status or authority. Fixed scope is MC21 only.
    """
    source_receipt(board_raw,ledger_raw,receipt,now)
    board=board_raw.decode("utf-8");ledger=json.loads(ledger_raw,object_pairs_hook=unique,parse_constant=nonfinite)
    require(type(ledger) is dict and set(ledger)=={"schema","status","milestones","requirements","tasks"} and ledger["schema"]=="arvectum.company.roadmap-traceability-candidate/1" and ledger["status"]=="draft","unsupported native ledger")
    require(type(ledger["milestones"]) is list and len(ledger["milestones"])==len(MILESTONES) and all(type(x) is str for x in ledger["milestones"]) and set(ledger["milestones"])==MILESTONES,"milestone scope drift")
    requirements=_index(ledger["requirements"],REQ_IDS)
    for row in requirements.values():
        require(set(row)=={"id","description","source","state"} and _text(row["description"]) and _text(row["source"]) and type(row["state"]) is str and row["state"] in STATES,"requirement shape")
    tasks=_index(ledger["tasks"],TASK_IDS)
    for row in tasks.values():
        require(set(row)=={"id","milestone","requirements","depends_on","description","state","evidence"} and type(row["milestone"]) is str and row["milestone"] in MILESTONES and type(row["state"]) is str and row["state"] in STATES and _text(row["description"]) and type(row["evidence"]) is list,"task shape")
        _ids(row["requirements"],REQ_IDS,nonempty=True);_ids(row["depends_on"],TASK_IDS)
        require(row["id"] not in row["depends_on"] and (row["state"]!="verified" or bool(row["evidence"])),"unsupported ledger evidence/dependency")
    marker=task_marker_observations(board);graph=task_dependency_observations(board);chain=review_supplied_board(board)
    require(set(marker["tasks"])==TASK_IDS and not marker["duplicate_ids"] and not marker["unparsed_markers"] and not graph["unparsed_markers"] and chain["unparsed_marker_rows"]==0,"native marker scope ambiguous")
    parsed={}
    for number,line in enumerate(board.splitlines(),1):
        m=ROW.fullmatch(line)
        if not m:continue
        check,i,milestone,title,refs,deps=m.groups();require(i not in parsed,"duplicate board identity")
        task=tasks[i];deps=[] if deps=="none" else deps.split(", ")
        require(milestone==task["milestone"] and title==task["description"] and refs.split(", ")==task["requirements"] and deps==task["depends_on"] and (check.lower()=="x")== (task["state"]=="verified"),"board/ledger drift")
        parsed[i]=number
    require(set(parsed)==TASK_IDS,"unsupported task row syntax")
    expected_edges={(i,d) for i,t in tasks.items() for d in t["depends_on"]}
    observed_edges={tuple(x) for x in graph["observed_literal_edges"]}
    require(observed_edges==expected_edges and len(graph["observed_literal_edges"])==len(expected_edges) and chain["observed_task_ids"]==len(TASK_IDS) and chain["observed_literal_edge_count"]==len(expected_edges),"literal link drift")
    rows=[]
    for x in chain["rows"]:
        i=x["task_id"];t=tasks[i];literal=x["source_marker_prerequisites"]
        require(set(literal)=={"open_marker_ids","checked_unverified_marker_ids","unknown_marker_ids"},"native dependency evidence missing")
        if x["observed_cycle_ids"] or x["incomplete_chain_declaration_ids"] or literal["unknown_marker_ids"]:
            hint="RECONCILE_LITERAL_DEPENDENCIES"
        elif literal["open_marker_ids"]:hint="REVIEW_OPEN_PREREQUISITE_MARKERS"
        elif literal["checked_unverified_marker_ids"]:hint="VERIFY_CHECKED_PREREQUISITE_EVIDENCE"
        else:hint="CHECK_AUTHORITY_ACCESS_AND_TASK_EVIDENCE"
        rows.append({"task_id":i,"title":t["description"],"source_line":parsed[i],"milestone":t["milestone"],"requirements":list(t["requirements"]),
                     "declared_ledger_state":t["state"],"board_marker_state":x["task_marker_state"],"declared_evidence_records":len(t["evidence"]),
                     "direct_prerequisite_ids":list(t["depends_on"]),"literal_reachable_prerequisite_ids":x["observed_reachable_prerequisite_ids"],
                     "literal_open_prerequisite_ids":literal["open_marker_ids"],"literal_checked_unverified_prerequisite_ids":literal["checked_unverified_marker_ids"],
                     "literal_unknown_prerequisite_ids":literal["unknown_marker_ids"],"literal_structural_observation":x["structural_observation"],"review_hint":hint,
                     "actual_operational_readiness":"UNKNOWN_NOT_ASSESSED","actual_acceptance_verified":False,"execution_authorized":False})
    counts=lambda k:dict(sorted(Counter(x[k] for x in rows).items()))
    return {"schema":SCHEMA,"source":dict(receipt),"scope":"AMC_NATIVE_MC_T001_T021_ONLY","source_status":"DATED_SOURCE_OBSERVATION",
            "counts":{"registered_tasks":len(rows),"board_markers":counts("board_marker_state"),"declared_ledger_states":counts("declared_ledger_state"),
                      "literal_dependency_edges":chain["observed_literal_edge_count"],"review_hints":counts("review_hint"),"actual_operational_readiness_unknown":len(rows)},
            "rows":rows,"complete_company_coverage":False,"remote_current_verified":False,"actual_acceptance_verified":False,
            "authority_access_freshness_assessed":False,"execution_authorized":False}


def validate_roadmap_tasks(value,board_raw,ledger_raw,receipt,now):
    """Consumer check against independently pinned original source, no redating."""
    expected=build_roadmap_tasks(board_raw,ledger_raw,receipt,now)
    require(type(value) is dict and json.dumps(value,sort_keys=True,allow_nan=False)==json.dumps(expected,sort_keys=True,allow_nan=False),"roadmap projection drift")
    return value
