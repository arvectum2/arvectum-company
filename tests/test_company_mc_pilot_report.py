"""Synthetic pilot pipeline; no actual project data, repository path or network."""
import copy
import io
import json
import unittest
from unittest.mock import patch

from tools.company_mc_brief_projection import project_brief_counts, EXAMINED, NO_BOARD, UNKNOWN
from tools.company_mc_local_board_read import observe_local_boards
from tools.company_mc_pilot_report import build_pilot_report, pilot_board_manifest, main, _bytes, _digest
from tools.owner_status_watch import git_blob_sha256

P="prior_pinned_native_boards_at_observed_public_remote_main"
OLD=b"- [ ] EX-001 old\n"
NEW=b"- [x] EX-001 changed\n- [ ] EX-002 new\n"
TIME="2026-01-01T10:00:00.000Z"


def fixture():
    registry={"a":"Example A","b":"Example B","c":"Example C","d":"Example D"}
    projects, rows=[],[]
    for i,(pid,label) in enumerate(registry.items()):
        n=2 if pid=="a" else 1
        pin=str(i+1)*40
        oid,sha=git_blob_sha256(OLD)
        boards=[dict(path=f"specs/{j}/tasks.md",blob_oid=oid,sha256=sha,bytes=len(OLD),
                     tasks={"EX-001":"open"}) for j in range(n)]
        projects.append(dict(project_id=pid,label=label,repository=f"repo-{pid}",commit=pin,
                             board_coverage="selected_native_tasks_boards",boards=boards))
        rows.append(dict(project_id=pid,label=label,coverage=EXAMINED,source_commit=pin,
                         counts=dict(native_boards_observed=n,open=n,checked_unverified=0,unknown_duplicate_id=0,
                                     strict_parser_pass=n,strict_parser_hold=0,unparsed_marker_rows=0,roadmap_sources_observed=0)))
    inv=dict(schema="arvectum.company.mc-task-source-inventory-candidate/1",
             coverage="partial_local_source_markers_not_actual_acceptance",complete_company_coverage=False,
             actual_acceptance_verified=False,execution_authorized=False,projects=projects)
    pin=_digest(_bytes(inv))
    totals=dict(projects=4,native_boards=5,marker_id_counts=dict(open=5,checked_unverified=0,unknown_duplicate_id=0),
                strict_pass=5,strict_hold=0,unparsed_marker_rows=0,roadmap_sources_observed=0,
                coverage_counts={EXAMINED:4,NO_BOARD:0,UNKNOWN:0})
    projection=project_brief_counts(registry=registry,observations=rows,expected_totals=totals)
    report=dict(base_inventory_sha256=pin,base_brief_sha256="f"*64,projection=projection,
                supplement=dict(base_brief_sha256="f"*64,local_summary=totals),
                current_refresh=dict(unknown_status=None,base_inventory_sha256=pin),as_of="2026-01-01",supplement_as_of="2026-01-01")
    watch=dict(schema="company.mc.existing-source-watch-summary/1",source_schema="arvectum.company.project-source-watch-report/1",
        source_as_of="2026-11-20",source_sha256="1911e34f4056d7201bae5524c366be698079da581219ff30aa244b87f1e1b126",
        source_blob="c4addaacf3381f789f2798d0b74cd2413a45d60e",report_sha256="e"*64,
        scanned_at="2026-01-01T01:00:00.123456+00:00",assessed_at=None,
        coverage=dict(projects=22,source_refs=35,os_exact_paths_delegated=5,review_signals=dict(
            changed_source_review_required=0,observed_source_unchanged=10,unscoped_repo_activity_review=6,
            incomplete_source_evidence=4,existing_os_collector_review_required=2)),
        automatic_approval=False,automatic_source_repin=False,canonical_status_modified=False,
        organizational_authority_provided=False,execution_authorized=False,business_stage_updated=False,actual_acceptance_verified=False)
    cfg=dict(schema="company.mc.pilot-local-read-config/1",pilot_projects=["Example A","Example B","Example C"],
             local_repositories={"repo-a":dict(local_path="/synthetic/a",commit="a"*40),
                                 "repo-b":dict(local_path="/synthetic/b",commit="b"*40)})
    return inv,report,watch,cfg


def fake_observe(source):
    def reader(repo,commit,path):
        if repo=="/synthetic/a" and path=="specs/1/tasks.md":
            raise OSError("unavailable")
        return git_blob_sha256(NEW)[0],NEW
    return observe_local_boards(source,reader=reader,clock=lambda:TIME)


def run(inv,report,watch,cfg,observe=fake_observe):
    return build_pilot_report(inv,report,watch,cfg,inventory_sha256=_digest(_bytes(inv)),observe=observe)


class PilotTests(unittest.TestCase):
    def test_selected_manifest_pins_unknown_and_unchanged_other_layers(self):
        inv,report,watch,cfg=fixture()
        before=copy.deepcopy((inv,report,watch,cfg));seen=[]
        def observe(source):
            seen.append(copy.deepcopy(source));return fake_observe(source)
        out=run(inv,report,watch,cfg,observe)
        self.assertEqual((inv,report,watch,cfg),before)
        self.assertEqual({k:v for k,v in out.items() if k not in ("source_watch_summary","local_board_review")},report)
        self.assertEqual(out["source_watch_summary"],watch)
        self.assertEqual(len(seen),1)
        manifest=seen[0]["prior_boards"]
        self.assertEqual(len(manifest),4)
        self.assertEqual([r["project_id"] for r in manifest],["a","a","b","c"])
        self.assertNotIn("tasks",manifest[0])
        review=out["local_board_review"]
        self.assertEqual(review["receipt_report_sha256"],_digest(_bytes(review["report"])))
        rows=review["report"]["receipt_review"]["source_results"]
        self.assertEqual([r["status"] for r in rows],["changed_text_counted","unknown_missing_receipt","changed_text_counted","unknown_missing_receipt"])
        groups={x["project_id"]:x for x in review["report"]["receipt_review"]["project_scope_summaries"]}
        self.assertIsNone(groups["a"]["counts"])
        self.assertEqual(groups["b"]["counts"]["open"],1)
        self.assertIsNone(groups["c"]["counts"])
        self.assertNotIn("d",groups)
        self.assertFalse(review["report"]["remote_current_verified"])
        self.assertNotIn("/synthetic",json.dumps(out))

    def test_manifest_for_runner_prevalidation_is_read_only(self):
        inv,report,watch,cfg=fixture()
        cfg["local_repositories"]={}
        manifest=pilot_board_manifest(inv,report,cfg,inventory_sha256=_digest(_bytes(inv)))
        self.assertEqual({r["repository"] for r in manifest},{"repo-a","repo-b","repo-c"})
        self.assertEqual(len(manifest),4)

    def test_previous_unscoped_local_layer_retained(self):
        inv,report,watch,cfg=fixture()
        other=dict(schema=cfg["schema"],pilot_projects=["Example D"],local_repositories={
            "repo-d":dict(local_path="/synthetic/d",commit="d"*40)})
        older=run(inv,report,watch,other)
        old=copy.deepcopy(older["local_board_review"]["report"]["receipt_review"]["source_results"][0])
        out=run(inv,older,watch,cfg)
        self.assertEqual(out["local_board_review"]["pilot_provenance"]["retained_nonpilot_paths"],1)
        self.assertEqual(next(r for r in out["local_board_review"]["report"]["receipt_review"]["source_results"] if r["project_id"]=="d"),old)
        self.assertEqual(out["current_refresh"],older["current_refresh"])
        self.assertEqual(out["projection"],older["projection"])

    def test_invalid_bindings_and_config_before_reader(self):
        for mutate in (
            lambda i,r,w,c:r.update(base_inventory_sha256="0"*64),
            lambda i,r,w,c:c.update(pilot_projects=["unknown"]),
            lambda i,r,w,c:c.update(pilot_projects=["Example A","Example A"]),
            lambda i,r,w,c:i["projects"][0]["boards"][0].update(path="../tasks.md"),
            lambda i,r,w,c:i["projects"][0]["boards"].append(copy.deepcopy(i["projects"][0]["boards"][0])),
            lambda i,r,w,c:w["coverage"].update(projects=23),
            lambda i,r,w,c:w["coverage"]["review_signals"].update(changed_source_review_required=1),
            lambda i,r,w,c:w.update(execution_authorized=True),
            lambda i,r,w,c:w.update(assessed_at="2026-01-01T01:00:00.123455Z"),
        ):
            i,r,w,c=fixture();mutate(i,r,w,c);called=[]
            with self.assertRaises(ValueError):
                run(i,r,w,c,lambda x:called.append(x))
            self.assertEqual(called,[])

    def test_cli_explicit_files_without_any_mapped_reader(self):
        i,r,w,c=fixture();c["local_repositories"]={}
        # No supplied checkout mapping: actual reader returns missing, no Git I/O.
        class Out:
            def __init__(self):self.buffer=io.BytesIO()
        out=Out()
        with patch("pathlib.Path.read_bytes",side_effect=[_bytes(x) for x in (i,r,w,c)]),patch("sys.stdout",out):
            self.assertEqual(main(["inv.json","report.json","watch.json","pilot.json"]),0)
        result=json.loads(out.buffer.getvalue())
        self.assertEqual(len(result["local_board_review"]["report"]["missing"]),4)
        self.assertEqual(result["projection"],r["projection"])
        self.assertEqual(result["current_refresh"],r["current_refresh"])
        bad=Out();err=io.StringIO()
        with patch("pathlib.Path.read_bytes",side_effect=[_bytes(i),_bytes(r),b'{"a":1,"a":2}',_bytes(c)]),patch("sys.stdout",bad),patch("sys.stderr",err):
            self.assertEqual(main(["inv.json","report.json","watch.json","pilot.json"]),1)
        self.assertEqual(bad.buffer.getvalue(),b"")


if __name__=="__main__":
    unittest.main()
