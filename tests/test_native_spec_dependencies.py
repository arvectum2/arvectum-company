import unittest

from tools.native_spec_inventory import task_dependency_observations as observe


class DependencyObservationsTests(unittest.TestCase):
    def get(self, text, identity):
        return observe(text)["task_links"][identity]

    def test_explicit_none_is_not_missing(self):
        report = observe("- [x] T001 text Dependencies: none.\n- [ ] T002 no declaration\n"
                         "- [ ] T003 текст Зависимости: нет.")
        self.assertEqual(report["task_links"]["T001"]["dependency_state"], "explicit_none")
        self.assertEqual(report["task_links"]["T002"]["dependency_state"], "unknown_unspecified")
        self.assertEqual(report["task_links"]["T003"]["dependency_state"], "explicit_none")
        self.assertEqual(report["task_links"]["T001"]["task_marker_state"], "checked_unverified")
        self.assertFalse(report["actual_acceptance_verified"])

    def test_positive_list_order_and_same_scope(self):
        report = observe("- [ ] MC-T003 Dependencies: MC-T002, MC-T001.\n"
                         "- [x] MC-T001\n- [ ] MC-T002")
        self.assertEqual(report["observed_literal_edges"],
                         [["MC-T003", "MC-T001"], ["MC-T003", "MC-T002"]])
        item = report["task_links"]["MC-T003"]
        self.assertEqual(item["dependency_state"], "literal_dependencies_matched")
        self.assertEqual(item["declarations"][0]["literal_mentions"], ["MC-T002", "MC-T001"])

    def test_partial_unresolved_and_self(self):
        report = observe("- [ ] T1 Dependencies: T1, T2, T999.\n- [ ] T2")
        item = report["task_links"]["T1"]
        self.assertEqual(item["dependency_state"], "partial_literal_dependencies")
        self.assertEqual(item["matched_dependency_ids"], ["T2"])
        self.assertEqual(item["unresolved_dependency_ids"],
                         {"T1": "self_reference", "T999": "unknown_target"})
        self.assertEqual(report["observed_literal_edges"], [["T1", "T2"]])

    def test_all_targets_unresolved(self):
        item = self.get("- [ ] T1 Зависимости: T404.", "T1")
        self.assertEqual(item["dependency_state"], "unknown_unresolved_dependencies")

    def test_duplicate_targets_and_sources(self):
        report = observe("- [ ] T1 Dependencies: T2.\n- [x] T2 Dependencies: T1.\n"
                         "- [ ] T2 Dependencies: none.")
        self.assertEqual(report["observed_literal_edges"], [])
        self.assertEqual(report["task_links"]["T1"]["unresolved_dependency_ids"],
                         {"T2": "duplicate_target_identity"})
        item = report["task_links"]["T2"]
        self.assertEqual(item["dependency_state"], "unknown_duplicate_task_identity")
        self.assertEqual([d["line"] for d in item["declarations"]], [2, 3])

    def test_duplicate_mentions_are_not_deduplicated(self):
        report = observe("- [ ] T1 Dependencies: T2, T2.\n- [ ] T2")
        self.assertEqual(report["observed_literal_edges"], [])
        item = report["task_links"]["T1"]
        self.assertEqual(item["dependency_state"], "unknown_duplicate_reference")
        self.assertEqual(item["declarations"][0]["literal_mentions"], ["T2", "T2"])

    def test_unsupported_grammar_is_unknown(self):
        for suffix in ("T2-T5", "T2–T5", "T2 and T3", "T2,",
                       "", "T2; T3", "T2 then later", "none, T2",
                       "T2. Dependencies: T3.", "T2 / T3"):
            with self.subTest(suffix=suffix):
                # Hyphenated stable IDs are legal; T2-T5 is one literal identity,
                # never expanded. En dash is unsupported.
                item = self.get("- [ ] T1 Dependencies: " + suffix, "T1")
                if suffix == "T2-T5":
                    self.assertEqual(item["declarations"][0]["literal_mentions"], [suffix])
                    self.assertEqual(item["dependency_state"], "unknown_unresolved_dependencies")
                else:
                    self.assertEqual(item["dependency_state"], "unknown_malformed")

    def test_unlabelled_prose_and_non_task_lines_are_not_edges(self):
        report = observe("- [ ] T1 follows T2\n- [ ] T2\n  Dependencies: T1\n"
                         "### Dependencies: T1")
        self.assertEqual(report["observed_literal_edges"], [])
        self.assertEqual(report["link_counts"], {"unknown_unspecified": 2})

    def test_nonstandard_and_unparsed_markers_are_conserved(self):
        report = observe("- [!] T1 Dependencies: T2.\n- [~] T2\n"
                         "- [ ] no explicit id")
        self.assertEqual(report["task_links"]["T1"]["task_marker_state"], "unknown_marker")
        self.assertEqual(report["task_links"]["T2"]["task_marker_state"], "unknown_marker")
        self.assertEqual(report["unparsed_markers"], [{"line": 3, "marker": " "}])
        self.assertEqual(report["observed_literal_edges"], [["T1", "T2"]])
        self.assertEqual(sum(report["link_counts"].values()), len(report["task_links"]))

    def test_empty_and_non_text(self):
        self.assertEqual(observe("")["task_links"], {})
        for value in (None, 2, [], b"text"):
            with self.assertRaises(ValueError):
                observe(value)


if __name__ == "__main__":
    unittest.main()
