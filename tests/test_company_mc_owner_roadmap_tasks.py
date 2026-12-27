"""AMC narrow current roadmap: stable IDs, explicit dated observations only."""
import copy,json,unittest
from datetime import datetime,timedelta,timezone
from tools.company_mc_owner_roadmap_tasks import (BOARD_PATH,LEDGER_PATH,SOURCE_SCHEMA,sha,build_roadmap_tasks,validate_roadmap_tasks)

NOW=datetime(2026,12,27,12,0,tzinfo=timezone.utc)


def fixture():
    req=[dict(id=f"MC-R{i:03d}",description=f"Requirement {i}",source="Synthetic",state="open") for i in range(1,15)]
    tasks=[dict(id=f"MC-T{i:03d}",description=f"Task {i}.",milestone="inventory",requirements=[req[(i-1)%14]["id"]],depends_on=[] if i==1 else [f"MC-T{i-1:03d}"],state="open",evidence=[]) for i in range(1,22)]
    return {"schema":"arvectum.company.roadmap-traceability-candidate/1","status":"draft","milestones":["inventory","briefs","controls","queues","projection","cadence"],"requirements":req,"tasks":tasks}


def raw(ledger,board=None):
    if board is None:
        board="\n".join(f"- [{'x' if t['state']=='verified' else ' '}] {t['id']} [{t['milestone']}] {t['description']} Requirements: {', '.join(t['requirements'])}. Dependencies: {', '.join(t['depends_on']) or 'none'}." for t in ledger["tasks"])+"\n"
    b=board.encode();l=json.dumps(ledger,ensure_ascii=False).encode()
    receipt={"schema":SOURCE_SCHEMA,"scope":"SUPPLIED_LOCAL_MAIN_OBSERVATION","revision":"a"*40,"board_path":BOARD_PATH,"board_sha256":sha(b),"ledger_path":LEDGER_PATH,"ledger_sha256":sha(l),"observed_at_utc":(NOW-timedelta(hours=1)).isoformat()}
    return b,l,receipt


class RoadmapTasks(unittest.TestCase):
    def test_current_fixed_scope_literal_counts_and_dated_unknown(self):
        b,l,r=raw(fixture());v=build_roadmap_tasks(b,l,r,NOW)
        self.assertEqual(v["counts"]["registered_tasks"],21);self.assertEqual(v["counts"]["board_markers"],{"open":21})
        self.assertEqual(v["counts"]["literal_dependency_edges"],20)
        self.assertEqual(v["counts"]["review_hints"],{"CHECK_AUTHORITY_ACCESS_AND_TASK_EVIDENCE":1,"REVIEW_OPEN_PREREQUISITE_MARKERS":20})
        self.assertEqual(v["rows"][-1]["literal_open_prerequisite_ids"],[f"MC-T{i:03d}" for i in range(1,21)])
        self.assertEqual(v["rows"][-1]["direct_prerequisite_ids"],["MC-T020"])
        self.assertEqual(v["counts"]["actual_operational_readiness_unknown"],21)
        self.assertTrue(all(x["actual_operational_readiness"]=="UNKNOWN_NOT_ASSESSED" and x["actual_acceptance_verified"] is False and x["execution_authorized"] is False for x in v["rows"]))
        self.assertEqual(validate_roadmap_tasks(v,b,l,r,NOW+timedelta(days=2)),v)
        self.assertEqual(v["source"]["observed_at_utc"],r["observed_at_utc"])

    def test_checked_declared_verified_is_not_actual_acceptance_or_ready(self):
        j=fixture();j["tasks"][0].update(state="verified",evidence=[{"ref":"synthetic","criterion":"fixture","version":"1","outcome":"pass"}]);b,l,r=raw(j)
        v=build_roadmap_tasks(b,l,r,NOW);a,c=v["rows"][:2]
        self.assertEqual(a["declared_ledger_state"],"verified");self.assertEqual(a["board_marker_state"],"checked_unverified");self.assertFalse(a["actual_acceptance_verified"])
        self.assertEqual(c["review_hint"],"VERIFY_CHECKED_PREREQUISITE_EVIDENCE");self.assertEqual(c["literal_checked_unverified_prerequisite_ids"],["MC-T001"])
        self.assertEqual(c["actual_operational_readiness"],"UNKNOWN_NOT_ASSESSED")

    def test_cycle_is_not_an_operational_readiness_decision(self):
        j=fixture();j["tasks"][0]["depends_on"]=["MC-T002"];b,l,r=raw(j);v=build_roadmap_tasks(b,l,r,NOW)
        self.assertEqual(v["rows"][0]["review_hint"],"RECONCILE_LITERAL_DEPENDENCIES");self.assertEqual(v["rows"][1]["review_hint"],"RECONCILE_LITERAL_DEPENDENCIES")
        self.assertEqual(v["rows"][-1]["actual_operational_readiness"],"UNKNOWN_NOT_ASSESSED")

    def test_board_ledger_drift_even_with_recomputed_source_pin(self):
        j=fixture();b,l,r=raw(j)
        for change in (lambda b:b.replace(b"Task 1.",b"Different title.",1),lambda b:b.replace(b"MC-R001.",b"MC-R002.",1),lambda b:b.replace(b"Dependencies: none.",b"Dependencies: MC-T002.",1),lambda b:b.replace(b"[ ] MC-T001",b"[x] MC-T001",1)):
            bb=change(b);rr=dict(r,board_sha256=sha(bb))
            with self.assertRaises(ValueError):build_roadmap_tasks(bb,l,rr,NOW)

    def test_scope_duplicates_unknown_ids_and_unsupported_ledger(self):
        for mutate in (lambda j:j['tasks'].pop(),lambda j:j['tasks'].__setitem__(-1,j['tasks'][0]),lambda j:j['tasks'][0].update(depends_on=['MC-T999']),lambda j:j['tasks'][0].update(requirements=['MC-R999']),lambda j:j['tasks'][0].update(undocumented='x')):
            j=fixture();mutate(j);b,l,r=raw(j)
            with self.assertRaises(ValueError):build_roadmap_tasks(b,l,r,NOW)

    def test_malformed_receipt_duplicate_json_or_forged_projection(self):
        b,l,r=raw(fixture())
        for rr in (dict(r,revision="abcd"),dict(r,observed_at_utc=(NOW+timedelta(seconds=1)).isoformat()),dict(r,board_sha256="0"*64),dict(r,board_path="../tasks.md"),dict(r,scope="REMOTE_CURRENT")):
            with self.assertRaises(ValueError):build_roadmap_tasks(b,l,rr,NOW)
        ll=l.replace(b'{"schema":',b'{"schema": "duplicate", "schema":',1)
        with self.assertRaises(ValueError):build_roadmap_tasks(b,ll,dict(r,ledger_sha256=sha(ll)),NOW)
        v=build_roadmap_tasks(b,l,r,NOW)
        for mutate in (lambda x:x['counts'].update(actual_operational_readiness_unknown=0),lambda x:x['rows'][0].update(actual_operational_readiness='READY'),lambda x:x['source'].update(observed_at_utc=NOW.isoformat()),lambda x:x['rows'].pop()):
            changed=copy.deepcopy(v);mutate(changed)
            with self.assertRaises(ValueError):validate_roadmap_tasks(changed,b,l,r,NOW)

if __name__=="__main__":unittest.main()
