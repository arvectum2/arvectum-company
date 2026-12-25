"""Entirely fictitious snapshots; no actual portfolio content."""
import copy
import unittest
from tools.company_portfolio_snapshot import validate_historical_portfolio_snapshot as validate


def fixture():
    return [dict(id=f"PORT-{n:03d}", label=f"Fictional item {n}",
                 repository=f"example-{n}", disposition="fixture-disposition",
                 recorded_priority="fixture-priority", role="fixture-role")
            for n in range(1, 9)]


class HistoricalPortfolioSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.canonical = fixture()
        self.rows = copy.deepcopy(self.canonical)
        self.commit = "a" * 40
        self.blobs = {"fictional-document": "b" * 40}

    def check(self, **overrides):
        args = dict(rows=self.rows, canonical_rows=self.canonical,
                    source_commit=self.commit, expected_commit=self.commit,
                    source_blobs=self.blobs, expected_blobs=self.blobs)
        return validate(**(args | overrides))

    def test_matching_historical_snapshot(self):
        self.assertIsNone(self.check())

    def test_order_not_semantic_and_inputs_not_mutated(self):
        rows = list(reversed(self.rows))
        before = copy.deepcopy(rows)
        self.assertIsNone(self.check(rows=rows))
        self.assertEqual(rows, before)

    def test_reject_missing_duplicate_or_unknown_portfolio_nodes(self):
        for rows in (self.rows[:-1], self.rows[:-1] + [self.rows[0]],
                     [{**self.rows[0], "id": "PORT-009"}] + self.rows[1:]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                self.check(rows=rows)

    def test_distinct_operational_project_inventory_not_portfolio(self):
        projects = [{**self.rows[i % 8], "id": f"PROJECT-{i+1:03d}"}
                    for i in range(23)]
        with self.assertRaises(ValueError):
            self.check(rows=projects)

    def test_reject_mismatching_canonical_fields(self):
        for key in ("label", "repository", "disposition", "recorded_priority", "role"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.check(rows=[{**self.rows[0], key: "different"}] + self.rows[1:])

    def test_reject_extra_fields_and_unknown_overlay(self):
        with self.assertRaises(ValueError):
            self.check(rows=[{**self.rows[0], "execution_overlay": "fixture"}] + self.rows[1:])

    def test_reject_missing_or_mismatched_pins(self):
        for overrides in ({"source_commit": "c" * 40},
                          {"source_blobs": {"fictional-document": "c" * 40}},
                          {"source_blobs": {}},
                          {"source_blobs": {"fictional-document": "b" * 40,
                                            "other": "c" * 40}}):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                self.check(**overrides)

    def test_malformed_types_and_hashes(self):
        for overrides in ({"rows": None}, {"source_commit": "a" * 39},
                          {"source_blobs": {"": "b" * 40}},
                          {"source_blobs": {"fixture": "z" * 40}},
                          {"canonical_rows": [dict()] * 8},
                          {"rows": [{**self.rows[0], "role": []}] + self.rows[1:]}):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                self.check(**overrides)
