"""Offline declared-version comparisons with fictitious inputs only."""
import copy
import unittest

from tools.aec001_declared_versions import compare_declared_versions as compare


def row(repo, versions=None, *, package="fastapi", include=True):
    return {"repository": "example/" + repo, "dependency_names": [package],
            "technologies": ([{"package": package, "declared_versions": versions}]
                             if include else [])}


class DeclaredVersionsTests(unittest.TestCase):
    def test_textual_difference_not_compatibility(self):
        out = compare([row("a", [">=0.115,<1.0"]), row("b", [">=0.115.0"])])
        p = out["shared_packages"][0]
        self.assertEqual(p["classification"], "different_textual_declarations")
        self.assertEqual(p["complete_comparable_repositories"], 2)
        self.assertFalse(out["compatibility_verified"])
        self.assertFalse(out["actual_runtime_versions_verified"])

    def test_matching_and_deterministic_order(self):
        rows = [row("A", ["~= 2.0", ">=1.0, < 3.0"]),
                row("b", [">=1.0,<3.0", "~=2.0", "~=2.0"])]
        seen = copy.deepcopy(rows)
        out = compare(rows)
        self.assertEqual(out, compare(rows[::-1]))
        self.assertEqual(out["shared_packages"][0]["classification"],
                         "matching_textual_declarations")
        self.assertEqual(rows, seen)

    def test_separator_styles_not_equated(self):
        p = compare([row("a", [">=1.0 <3.0"]),
                     row("b", [">=1.0,<3.0"])])["shared_packages"][0]
        self.assertEqual(p["classification"], "different_textual_declarations")
        self.assertEqual(p["consumers"][0]["recognized_constraints"], [">=1.0 <3.0"])

    def test_missing_and_partial_do_not_match(self):
        out = compare([row("a", ["1.0"]), row("b", None), row("c", [], include=False),
                       row("d", ["1.0", "opaque"]), row("e", [])])
        p = out["shared_packages"][0]
        self.assertEqual(p["classification"], "insufficient_comparable_declarations")
        self.assertEqual(p["complete_comparable_repositories"], 1)
        self.assertEqual(p["unknown_or_partial_repositories"], 4)
        self.assertEqual([x["evidence"] for x in p["consumers"]],
                         ["complete", "unknown", "unknown", "partial", "unknown"])
        self.assertNotIn("opaque", repr(out))

    def test_difference_and_unknown_retained(self):
        p = compare([row("a", ["1.0"]), row("b", ["2.0"]),
                     row("c", ["unspecified/complex"])])["shared_packages"][0]
        self.assertEqual(p["classification"], "different_textual_declarations")
        self.assertEqual(p["unknown_or_partial_repositories"], 1)

    def test_redacted_unsupported_never_emitted(self):
        bad = ["direct Git reference (URL redacted)", "https://example.invalid/x",
               "file:/tmp/example", "token123", "1.2+opaque-value", "1"*40]
        out = compare([row("a", bad), row("b", ["^1.2.3"])])
        p = out["shared_packages"][0]
        self.assertEqual(p["consumers"][0]["recognized_constraints"], [])
        for value in bad:
            self.assertNotIn(value, repr(out))

    def test_conservative_supported_version_clauses(self):
        values = [">=0.115.0", "^19.2.4", "1.2.3-rc.1", "2.0.*", "<3.0"]
        p = compare([row("a", values), row("b", values)])["shared_packages"][0]
        self.assertEqual(p["classification"], "matching_textual_declarations")
        self.assertEqual(p["consumers"][0]["recognized_constraints"], sorted(values))

    def test_duplicate_and_alias_rejected(self):
        for alias in ("A", "a.git", "a/"):
            with self.assertRaises(ValueError):
                compare([row("a", ["1.0"]), row(alias, ["1.0"])])

    def test_inconsistent_or_malformed_rows_rejected(self):
        cases = [None, {}, [{"repository":"example/a","dependency_names":42}],
                 [row("a", "1.0")], [row("a", [True])]]
        bad = row("a", ["1.0"]); bad["technologies"] *= 2; cases.append([bad])
        bad = row("a", ["1.0"]); bad["dependency_names"] = []; cases.append([bad])
        for records in cases:
            with self.subTest(records=records), self.assertRaises(ValueError):
                compare(records)

    def test_unshared_and_empty_explicit_not_complete_coverage(self):
        self.assertEqual(compare([row("a", ["1.0"])])["shared_packages"], [])
        out = compare([])
        self.assertEqual(out["repo_count"], 0)
        self.assertEqual(out["shared_packages"], [])
        self.assertFalse(out["complete_coverage_verified"])


if __name__ == "__main__":
    unittest.main()
