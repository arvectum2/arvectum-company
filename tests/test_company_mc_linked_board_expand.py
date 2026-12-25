"""Fictitious linked-board expansion; no actual project data or network."""
import copy
import io
import json
import unittest
from unittest.mock import patch

from tools.company_mc_linked_board_expand import expand_report_input, main, _json_bytes, _digest
from tools.company_mc_brief_projection import project_brief_counts, NO_BOARD, EXAMINED, UNKNOWN
from tools.company_mc_source_supplements import project_source_supplements, PUBLIC_REMOTE, ISOLATED

DATE="2026-01-01"
METRICS=("native_boards","open_markers","literal_definition_ids","unparsed_marker_rows")
PH, LH = "a"*64, "b"*64


def fixture():
    registry={"old":"Example A","new":"Example B","isolated":"Example C"}
    base_counts=dict(native_boards_observed=0,roadmap_sources_observed=0,checked_unverified=None,
                     open=None,unknown_duplicate_id=None,strict_parser_pass=None,
                     strict_parser_hold=None,unparsed_marker_rows=None)
    base=[dict(project_id=k,label=v,coverage=NO_BOARD,source_commit=ch*40,counts=base_counts)
          for (k,v),ch in zip(registry.items(),"abc")]
    totals=dict(projects=3,native_boards=0,marker_id_counts=dict(checked_unverified=None,open=None,unknown_duplicate_id=None),
                strict_pass=None,strict_hold=None,unparsed_marker_rows=None,roadmap_sources_observed=0,
                coverage_counts={EXAMINED:0,NO_BOARD:3,UNKNOWN:0})
    p=project_brief_counts(registry=registry,observations=base,expected_totals=totals)
    old=[dict(project_id="old",source_scope=PUBLIC_REMOTE,source_id="example/first",source_commit="d"*40,
              source_report_sha256="e"*64,counts=dict(zip(METRICS,(1,2,None,0)))),
         dict(project_id="isolated",source_scope=ISOLATED,source_id="opaque:isolated",source_commit="e"*40,
              source_report_sha256="e"*64,counts=dict(zip(METRICS,(None,1,3,1))))]
    summary={PUBLIC_REMOTE:dict(observed_projects=1,counts=old[0]["counts"],known_observations=dict(zip(METRICS,(1,1,0,1)))),
             ISOLATED:dict(observed_projects=1,counts=old[1]["counts"],known_observations=dict(zip(METRICS,(0,1,1,1))))}
    prior=dict(as_of=DATE,supplement_as_of=DATE,base_brief_sha256="f"*64,base_inventory_sha256="1"*64,
               projection=p,supplement=dict(schema="company.mc.source-supplements/1",base_brief_sha256="f"*64,
                   remote_report_sha256="e"*64,local_summary=p["summary"],projection=project_source_supplements(
                     registry=registry,observations=old,expected_totals=summary)),
               current_refresh=dict(base_inventory_sha256="1"*64,opaque_unchanged={"unknown":None}))
    def board(name,h,counts):
        path="specs/"+name+"/tasks.md";ids=sum(counts.values())
        return dict(label="Example B",repo="second",commit="b"*40,path=path,sha256=h*64,ids=ids,counts=counts,
                    marker_occurrences=ids,duplicate_ids=0,unparsed_markers=0,strict_parser="PASS",
                    acceptance_verified=False,source_scope="public_remote_pinned_linked_integration_or_review_board",
                    observed_utc=DATE+"T10:00:00.000Z",blob_oid=h*40,bytes=100,
                    url="https://github.com/example/second/blob/"+"b"*40+"/"+path,
                    source_refs=[dict(path="docs/roadmap.md",line=1,link_label="Tasks")],complete_project_coverage=False)
    linked=dict(schema="arvectum.company.mc-linked-board-and-roadmap-evidence/1",prior_gap_report_sha256="2"*64,
                scope="Explicit linked boards only",source_observer_sha256="3"*64,source_docs_observed=1,
                linked_boards=dict(boards=2,ids=6,open_markers=4,checked_unverified=2,duplicate_ids=0,unparsed_markers=0,marker_occurrences=6),
                linked_board_rows=[board("one","4",{"open":3}),board("two","5",{"open":1,"checked_unverified":2})],
                roadmap_context_rows=[],complete_company_coverage=False,actual_acceptance_verified=False,execution_authorized=False)
    return prior,linked


def run(p,l):
    return expand_report_input(p,l,prior_input_sha256=PH,linked_report_sha256=LH)


class ExpandTests(unittest.TestCase):
    def test_group_pinned_boards_and_preserve_historic_layers(self):
        p,l=fixture();before=copy.deepcopy((p,l));out=run(p,l)
        self.assertEqual((p,l),before)
        for k in set(p)-{"supplement"}:
            self.assertEqual(_json_bytes(out[k]),_json_bytes(p[k]))
        s=out["supplement"];m=s["source_report_manifest"]
        self.assertEqual(s["remote_report_sha256"],_digest(_json_bytes(m)))
        self.assertEqual(m["prior_input_sha256"],PH)
        self.assertEqual(m["linked_board_report_sha256"],LH)
        self.assertEqual(m["prior_remote_report_sha256"],p["supplement"]["remote_report_sha256"])
        self.assertEqual(len(m["linked_board_provenance"]),2)
        self.assertEqual(m["linked_source_groups"][0]["counts"],dict(native_boards=2,open_markers=4,literal_definition_ids=None,unparsed_marker_rows=0))
        q=s["projection"]["summary"][PUBLIC_REMOTE]
        self.assertEqual(q["counts"],dict(native_boards=3,open_markers=6,literal_definition_ids=None,unparsed_marker_rows=0))
        self.assertEqual(q["known_observations"]["literal_definition_ids"],0)
        self.assertEqual(q["observed_projects"],2)
        self.assertEqual(s["projection"]["summary"][ISOLATED],p["supplement"]["projection"]["summary"][ISOLATED])
        self.assertTrue(all(r["source_report_sha256"]==s["remote_report_sha256"] for c in s["projection"]["cards"] for r in c["supplements"]))
        self.assertEqual(s["local_summary"],p["projection"]["summary"])

    def test_order_deterministic_for_same_bound_input_hashes(self):
        p,l=fixture();out=run(p,l);l["linked_board_rows"].reverse()
        self.assertEqual(run(p,l),out)

    def test_reject_duplicate_mixed_and_overlapping_scope(self):
        for mutate in (
            lambda p,l:l["linked_board_rows"].append(copy.deepcopy(l["linked_board_rows"][0])),
            lambda p,l:l["linked_board_rows"][1].update(repo="another"),
            lambda p,l:l["linked_board_rows"][1].update(commit="0"*40),
            lambda p,l:l["linked_board_rows"][0].update(label="Example A"),
            lambda p,l:l["linked_board_rows"][0].update(label="Example C"),
            lambda p,l:l["linked_board_rows"][0].update(label="Unknown"),
            lambda p,l:l["linked_board_rows"][0].update(path="../tasks.md"),
            lambda p,l:l["linked_board_rows"][0].update(url="https://example.test/other"),
        ):
            p,l=fixture();mutate(p,l)
            with self.assertRaises(ValueError):run(p,l)

    def test_reject_counts_flags_date_or_prior_binding_drift(self):
        for mutate in (
            lambda p,l:l["linked_boards"].update(open_markers=5),
            lambda p,l:l["linked_board_rows"][0]["counts"].update(open=None),
            lambda p,l:l["linked_board_rows"][0].update(ids=4),
            lambda p,l:l["linked_board_rows"][0].update(marker_occurrences=2),
            lambda p,l:l["linked_board_rows"][0].update(duplicate_ids=1),
            lambda p,l:l["linked_board_rows"][0].update(acceptance_verified=True),
            lambda p,l:l["linked_board_rows"][0].update(observed_utc="2026-01-02T10:00:00Z"),
            lambda p,l:p["current_refresh"].update(base_inventory_sha256="0"*64),
            lambda p,l:p["supplement"].update(remote_report_sha256="0"*64),
            lambda p,l:p["projection"]["summary"].update(native_boards=1),
        ):
            p,l=fixture();mutate(p,l)
            with self.assertRaises(ValueError):run(p,l)

    def test_cli_exact_bytes_and_no_partial_output(self):
        p,l=fixture();pb,lb=_json_bytes(p),_json_bytes(l)
        class Out:
            def __init__(self):self.buffer=io.BytesIO()
        out=Out()
        with patch("pathlib.Path.read_bytes",side_effect=[pb,lb]),patch("sys.stdout",out):
            self.assertEqual(main(["prior.json","linked.json"]),0)
        result=json.loads(out.buffer.getvalue())
        manifest=result["supplement"]["source_report_manifest"]
        self.assertEqual(manifest["prior_input_sha256"],_digest(pb))
        self.assertEqual(manifest["linked_board_report_sha256"],_digest(lb))
        self.assertEqual(result["current_refresh"],p["current_refresh"])
        out=Out();err=io.StringIO()
        with patch("pathlib.Path.read_bytes",side_effect=[pb,b'{"schema":null,"schema":null}']),patch("sys.stdout",out),patch("sys.stderr",err):
            self.assertEqual(main(["prior.json","linked.json"]),1)
        self.assertEqual(out.buffer.getvalue(),b"")
        self.assertIn("no report emitted",err.getvalue())


if __name__=="__main__":
    unittest.main()
