"""Offline tests for declared stack overlap; all records are synthetic."""
import importlib.util
from pathlib import Path
import unittest

FILE = Path(__file__).resolve().parents[1] / "tools/aec001_stack_overlap.py"
spec = importlib.util.spec_from_file_location("aec_stack_overlap", FILE)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def record(name, deps=(), actions=None):
    return {
        "repository": "example/" + name,
        "dependency_names": list(deps),
        "common_github_action_refs": {} if actions is None else actions,
    }


class DeclaredOverlapTests(unittest.TestCase):
    def test_shared_allowlisted(self):
        report = m.compare_declared_stacks([
            record("B", ["react", "unknown", "next"]),
            record("a", ["react", "react", "unknown"]),
        ])
        self.assertEqual(report["shared_dependency_names"], [{
            "package": "react", "display": "React",
            "consumers": ["example/a", "example/b"],
        }])
        self.assertEqual(report["repo_count"], 2)

    def test_drift_across_repos(self):
        report = m.compare_declared_stacks([
            record("a", actions={"actions/checkout": ["v4", "v4"]}),
            record("b", actions={"actions/checkout": ["v6"]}),
        ])
        self.assertEqual(report["ci_action_version_drift"], [{
            "action": "actions/checkout",
            "reference_versions": ["v4", "v6"],
            "consumer_repo_count": 2,
        }])

    def test_single_repo_drift_not_cross_product(self):
        report = m.compare_declared_stacks([
            record("a", actions={"actions/checkout": ["v4", "v6"]}),
        ])
        self.assertEqual(report["ci_action_version_drift"], [])

    def test_same_reference_no_drift(self):
        report = m.compare_declared_stacks([
            record("a", actions={"actions/checkout": ["v4.1.0"]}),
            record("b", actions={"actions/checkout": ["v4.1.0"]}),
        ])
        self.assertEqual(report["ci_action_version_drift"], [])

    def test_commit_refs_are_counted(self):
        report = m.compare_declared_stacks([
            record("a", actions={"actions/checkout": ["a" * 40]}),
            record("b", actions={"actions/checkout": ["b" * 40]}),
        ])
        self.assertEqual(len(report["ci_action_version_drift"]), 1)

    def test_unclassified_refs_not_output(self):
        report = m.compare_declared_stacks([
            record("a", actions={"actions/checkout": ["custom-ref"],
                                 "other/tool": ["v1"]}),
            record("b", actions={"actions/checkout": ["v4"]}),
        ])
        self.assertEqual(report["unclassified_action_references"], 2)
        self.assertNotIn("custom-ref", repr(report))
        self.assertNotIn("other/tool", repr(report))
        self.assertEqual(report["ci_action_version_drift"], [])

    def test_order_invariant(self):
        rows = [record("b", ["react", "next"]),
                record("a", ["next", "react"])]
        self.assertEqual(m.compare_declared_stacks(rows),
                         m.compare_declared_stacks(list(reversed(rows))))

    def test_duplicate_identity_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            m.compare_declared_stacks([record("a"), record("A")])

    def test_missing_evidence_rejected(self):
        bad_records = [None, {}, {"repository": "example/a"},
                       record("a", actions={"actions/x": "v4"}),
                       record("a", [1]), record("a", actions={"actions/x": [1]})]
        for bad in bad_records:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                m.compare_declared_stacks([bad])

    def test_noncanonical_identity_rejected(self):
        for name in ("../a", "..", ".", "/a"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                m.compare_declared_stacks([record(name)])

    def test_empty_explicit_and_scope(self):
        report = m.compare_declared_stacks([])
        self.assertEqual(report["repo_count"], 0)
        self.assertEqual(report["shared_dependency_names"], [])
        self.assertTrue(report["no_runtime_claim"])
        self.assertTrue(report["no_semantic_duplication_claim"])

    def test_nonlist_rejected(self):
        with self.assertRaises(ValueError):
            m.compare_declared_stacks(None)


if __name__ == "__main__":
    unittest.main()
