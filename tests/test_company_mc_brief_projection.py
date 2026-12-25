"""Fictitious inputs only; no actual project names, revisions or task text."""
import copy
import unittest
from tools.company_mc_brief_projection import project_brief_counts as project, EXAMINED, NO_BOARD, UNKNOWN


class BriefProjectionTests(unittest.TestCase):
    def setUp(self):
        self.registry = {"fake-1": "Example A", "fake-2": "Example B", "fake-3": "Example C"}
        counts = dict(native_boards_observed=2, checked_unverified=4, open=3,
                      unknown_duplicate_id=1, strict_parser_pass=1,
                      strict_parser_hold=1, unparsed_marker_rows=2, roadmap_sources_observed=1)
        self.rows = [
            dict(project_id="fake-1", label="Example A", coverage=EXAMINED,
                 source_commit="a"*40, counts=counts),
            dict(project_id="fake-2", label="Example B", coverage=NO_BOARD,
                 source_commit="b"*40, counts={k: 0 if k=="native_boards_observed" else
                 2 if k=="roadmap_sources_observed" else None for k in counts}),
            dict(project_id="fake-3", label="Example C", coverage=UNKNOWN,
                 source_commit=None, counts=dict.fromkeys(counts))]
        self.totals = dict(projects=3,native_boards=2,marker_id_counts=dict(
            checked_unverified=4,open=3,unknown_duplicate_id=1),strict_pass=1,
            strict_hold=1,unparsed_marker_rows=2,roadmap_sources_observed=3,
            coverage_counts={EXAMINED:1,NO_BOARD:1,UNKNOWN:1})

    def run_projection(self, **overrides):
        kw = dict(registry=self.registry,observations=self.rows,expected_totals=self.totals)
        return project(**(kw|overrides))

    def test_totals_and_unknown_separate(self):
        p=self.run_projection()
        self.assertEqual(p["summary"],self.totals)
        self.assertEqual(p["cards"][1]["counts"]["native_boards_observed"],0)
        self.assertIsNone(p["cards"][1]["counts"]["open"])
        self.assertIsNone(p["cards"][2]["counts"]["native_boards_observed"])
        self.assertFalse(p["actual_acceptance_verified"])
        self.assertFalse(p["complete_company_coverage"])
        self.assertTrue(all(not row["remote_current_verified"] for row in p["cards"]))

    def test_order_deterministic_no_mutation(self):
        before=copy.deepcopy(self.rows)
        a=self.run_projection()
        self.assertEqual(a,self.run_projection(observations=self.rows[::-1]))
        a["cards"][0]["counts"]["open"]=99
        self.assertEqual(before,self.rows)

    def mutate_row(self,index,mutate):
        rows=copy.deepcopy(self.rows);mutate(rows[index])
        with self.assertRaises(ValueError):self.run_projection(observations=rows)

    def test_identity_missing_duplicate_mismatch(self):
        for bad in (self.rows[:-1],self.rows[:2]+[self.rows[0]]):
            with self.assertRaises(ValueError):self.run_projection(observations=bad)
        self.mutate_row(0,lambda r:r.update(project_id="other"))
        self.mutate_row(0,lambda r:r.update(label="Different"))
        with self.assertRaises(ValueError):self.run_projection(registry={"a":"A","b":"A"})

    def test_historical_extra_fields_rejected(self):
        self.mutate_row(0,lambda r:r.update(historical_cards=[]))
        self.mutate_row(0,lambda r:r.update(priority="invented"))
        self.mutate_row(0,lambda r:r.update(acceptance_verified=True))

    def test_unknown_is_not_zero_or_revision(self):
        self.mutate_row(2,lambda r:r["counts"].update(open=0))
        self.mutate_row(2,lambda r:r.update(source_commit="c"*40))
        self.mutate_row(1,lambda r:r["counts"].update(open=0))
        self.mutate_row(1,lambda r:r["counts"].update(native_boards_observed=False))

    def test_known_requires_explicit_valid_counts_and_revision(self):
        for value in (-1, True, 1.0, None):
            self.mutate_row(0,lambda r:r["counts"].update(open=value))
        self.mutate_row(0,lambda r:r.update(source_commit=None))
        self.mutate_row(0,lambda r:r.update(source_commit="a"*39))
        self.mutate_row(0,lambda r:r["counts"].update(strict_parser_hold=0))
        self.mutate_row(0,lambda r:r["counts"].update(native_boards_observed=0))
        self.mutate_row(0,lambda r:r["counts"].pop("open"))

    def test_aggregate_mismatch_and_boolean_float_not_integer(self):
        for value in (True,2.0,3,-1):
            bad=copy.deepcopy(self.totals);bad["native_boards"]=value
            with self.assertRaises(ValueError):self.run_projection(expected_totals=bad)
        bad=copy.deepcopy(self.totals);bad["marker_id_counts"]["open"]=2
        with self.assertRaises(ValueError):self.run_projection(expected_totals=bad)
        bad=copy.deepcopy(self.totals);bad["coverage_counts"][UNKNOWN]=True
        with self.assertRaises(ValueError):self.run_projection(expected_totals=bad)

    def single_coverage(self,index):
        row=copy.deepcopy(self.rows[index])
        counts=row["counts"]
        expected=dict(projects=1,native_boards=counts["native_boards_observed"],
                      marker_id_counts={k:counts[k] for k in ("checked_unverified","open","unknown_duplicate_id")},
                      strict_pass=counts["strict_parser_pass"],strict_hold=counts["strict_parser_hold"],
                      unparsed_marker_rows=counts["unparsed_marker_rows"],
                      roadmap_sources_observed=counts["roadmap_sources_observed"],
                      coverage_counts={k:int(row["coverage"]==k) for k in (EXAMINED,NO_BOARD,UNKNOWN)})
        return row,expected

    def test_all_unknown_aggregate_null(self):
        row,expected=self.single_coverage(2)
        kw=dict(registry={row["project_id"]:row["label"]},observations=[row],expected_totals=expected)
        self.assertEqual(project(**kw)["summary"],expected)
        for key in ("native_boards","strict_pass","strict_hold","unparsed_marker_rows","roadmap_sources_observed"):
            bad=copy.deepcopy(expected);bad[key]=0
            with self.assertRaises(ValueError):project(**(kw|dict(expected_totals=bad)))
        for key in expected["marker_id_counts"]:
            bad=copy.deepcopy(expected);bad["marker_id_counts"][key]=0
            with self.assertRaises(ValueError):project(**(kw|dict(expected_totals=bad)))

    def test_all_no_board_aggregate_zero_boards_unknown_markers(self):
        row,expected=self.single_coverage(1)
        kw=dict(registry={row["project_id"]:row["label"]},observations=[row],expected_totals=expected)
        p=project(**kw)["summary"]
        self.assertEqual(p["native_boards"],0)
        self.assertEqual(p["roadmap_sources_observed"],2)
        self.assertIsNone(p["marker_id_counts"]["open"])
        bad=copy.deepcopy(expected);bad["marker_id_counts"]["open"]=0
        with self.assertRaises(ValueError):project(**(kw|dict(expected_totals=bad)))
        bad=copy.deepcopy(expected);bad["native_boards"]=None
        with self.assertRaises(ValueError):project(**(kw|dict(expected_totals=bad)))

    def test_examined_explicit_zero_and_mixed_unknown(self):
        row,expected=self.single_coverage(0)
        for key in ("checked_unverified","open","unknown_duplicate_id","unparsed_marker_rows","roadmap_sources_observed"):
            row["counts"][key]=0
        expected["marker_id_counts"]=dict.fromkeys(expected["marker_id_counts"],0)
        expected["unparsed_marker_rows"]=0
        expected["roadmap_sources_observed"]=0
        kw=dict(registry={row["project_id"]:row["label"]},observations=[row],expected_totals=expected)
        self.assertEqual(project(**kw)["summary"]["marker_id_counts"]["open"],0)
        bad=copy.deepcopy(expected);bad["marker_id_counts"]["open"]=None
        with self.assertRaises(ValueError):project(**(kw|dict(expected_totals=bad)))
        unknown=self.rows[2]
        kw["registry"][unknown["project_id"]]=unknown["label"]
        kw["observations"].append(unknown)
        expected["projects"]=2
        expected["coverage_counts"][UNKNOWN]=1
        self.assertEqual(project(**kw)["summary"],expected)
