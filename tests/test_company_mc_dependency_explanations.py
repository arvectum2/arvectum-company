import copy
import unittest

from tools.company_mc_dependency_explanations import explain_dependency_observations as explain
from tools.native_spec_inventory import task_marker_observations, task_dependency_observations


def observe(text):
    return task_marker_observations(text)["tasks"], task_dependency_observations(text)


def by_id(result):
    return {r["task_id"]: r for r in result["rows"]}


class DependencyExplanationTests(unittest.TestCase):
    def test_open_and_checked_not_accepted(self):
        markers, graph = observe("- [ ] T1 Dependencies: none.\n"
                                 "- [x] T2 Dependencies: T1.\n"
                                 "- [ ] T3 Dependencies: T1, T2.")
        r = explain(markers, graph)
        rows = by_id(r)
        self.assertEqual(rows["T1"]["explanation"], "no_prerequisites_declared")
        self.assertEqual(rows["T1"]["matched_prerequisites"], [])
        self.assertEqual(rows["T2"]["task_marker_state"], "checked_unverified")
        self.assertEqual(rows["T3"]["matched_prerequisites"],
                         [{"task_id": "T1", "task_marker_state": "open", "reason": "source_marker_open"},
                          {"task_id": "T2", "task_marker_state": "checked_unverified",
                           "reason": "source_marker_checked_unverified"}])
        self.assertEqual(rows["T3"]["explanation"], "prerequisite_acceptance_unverified")
        self.assertEqual(r["observed_literal_edge_count"], 3)
        self.assertFalse(r["actual_acceptance_verified"])
        self.assertFalse(r["operational_readiness_assessed"])

    def test_missing_graph_and_row_remain_unknown(self):
        markers, graph = observe("- [ ] T1 Dependencies: none.\n- [ ] T2")
        full = explain(markers, graph)
        self.assertEqual(by_id(full)["T2"]["dependency_observation"], "unknown_unspecified")
        self.assertIsNone(by_id(full)["T2"]["matched_prerequisites"])
        partial = copy.deepcopy(graph)
        del partial["task_links"]["T1"]
        row = by_id(explain(markers, partial))["T1"]
        self.assertEqual(row["dependency_observation"], "graph_observation_missing")
        self.assertIsNone(row["matched_prerequisites"])
        missing = explain(markers)
        self.assertIsNone(missing["observed_literal_edge_count"])
        self.assertIsNone(missing["unparsed_marker_rows"])
        self.assertEqual(missing["explanation_counts"], {"dependency_observation_unknown": 2})
        self.assertEqual(explain({}, None)["task_count"], 0)

    def test_partial_target_observation_retains_exact_reasons(self):
        markers, graph = observe("- [ ] T1 Dependencies: T1, T2, T3, T4.\n"
                                 "- [!] T2\n- [ ] T3\n- [x] T3\n- [ ] no ID")
        r = explain(markers, graph)
        row = by_id(r)["T1"]
        self.assertEqual(row["dependency_observation"], "partial_literal_dependencies")
        self.assertEqual(row["explanation"], "dependency_observation_unknown")
        self.assertEqual(row["matched_prerequisites"],
                         [{"task_id": "T2", "task_marker_state": "unknown_marker",
                           "reason": "source_marker_unknown"}])
        self.assertEqual(row["unresolved_references"],
                         [{"task_id": "T1", "reason": "self_reference"},
                          {"task_id": "T3", "reason": "duplicate_target_identity"},
                          {"task_id": "T4", "reason": "unknown_target"}])
        self.assertEqual(by_id(r)["T3"]["dependency_observation"], "unknown_duplicate_task_identity")
        self.assertEqual(r["unparsed_marker_rows"], 1)
        self.assertFalse(r["complete_project_coverage"])

    def test_cycles_not_execution_order(self):
        markers, graph = observe("- [ ] T1 Dependencies: T2.\n- [x] T2 Dependencies: T1.")
        r = explain(markers, graph)
        self.assertEqual(r["observed_literal_edge_count"], 2)
        self.assertEqual(r["explanation_counts"], {"prerequisite_acceptance_unverified": 2})
        self.assertFalse(r["operational_readiness_assessed"])

    def test_mismatched_graph_rejected(self):
        markers, graph = observe("- [ ] T1 Dependencies: T2.\n- [ ] T2")
        for change in (
            lambda d: d["task_links"]["T1"].update(task_marker_state="checked_unverified"),
            lambda d: d["task_links"]["T1"].update(matched_dependency_ids=["T3"]),
            lambda d: d["task_links"]["T1"].update(matched_dependency_ids=[]),
            lambda d: d["task_links"]["T1"].update(dependency_state="explicit_none"),
            lambda d: d["observed_literal_edges"].clear(),
            lambda d: d["observed_literal_edges"].append(["T1", "T2"]),
            lambda d: d.update(actual_acceptance_verified=True),
        ):
            bad = copy.deepcopy(graph)
            change(bad)
            with self.assertRaises(ValueError):
                explain(markers, bad)
        with self.assertRaises(ValueError):
            explain({"T1": "invented"}, graph)
        with self.assertRaises(ValueError):
            explain({"T1": "open"}, graph)

    def test_retained_literal_declarations_bind_normalized_state(self):
        markers, graph = observe("- [ ] T1 Dependencies: T2.\n- [ ] T2")
        # Forge internally consistent state/edge fields while leaving the actual
        # declaration mentioning T2. Refuse the invented explicit-none explanation.
        forged = copy.deepcopy(graph)
        forged["task_links"]["T1"].update(dependency_state="explicit_none",
                                           matched_dependency_ids=[],
                                           unresolved_dependency_ids={})
        forged["observed_literal_edges"].clear()
        with self.assertRaises(ValueError):
            explain(markers, forged)
        for change in (
            lambda r: r["declarations"][0].update(literal_mentions=["T3"]),
            lambda r: r["declarations"][0].update(literal_mentions=["T2", "T3"]),
            lambda r: r["declarations"][0].update(declaration="malformed"),
            lambda r: r["declarations"][0].update(declaration="duplicate_reference"),
            lambda r: r["declarations"].clear(),
            lambda r: r["declarations"].append(copy.deepcopy(r["declarations"][0])),
        ):
            bad = copy.deepcopy(graph)
            change(bad["task_links"]["T1"])
            with self.assertRaises(ValueError):
                explain(markers, bad)

    def test_literal_unknown_and_duplicate_shapes_preserved(self):
        markers, graph = observe("- [ ] T1 Dependencies: T2, T2.\n"
                                 "- [ ] T2 Dependencies: invalid text\n"
                                 "- [ ] T3 Dependencies: none.\n- [x] T3")
        r = by_id(explain(markers, graph))
        self.assertEqual(r["T1"]["dependency_observation"], "unknown_duplicate_reference")
        self.assertEqual(r["T2"]["dependency_observation"], "unknown_malformed")
        self.assertEqual(r["T3"]["dependency_observation"], "unknown_duplicate_task_identity")
        bad = copy.deepcopy(graph)
        bad["task_links"]["T3"]["declarations"].pop()
        with self.assertRaises(ValueError):
            explain(markers, bad)

    def test_wrong_unresolved_reason_rejected(self):
        markers, graph = observe("- [ ] T1 Dependencies: T999.")
        graph["task_links"]["T1"]["unresolved_dependency_ids"]["T999"] = "self_reference"
        with self.assertRaises(ValueError):
            explain(markers, graph)

    def test_no_mutation_or_extra_text_output(self):
        markers, graph = observe("- [ ] T1 Dependencies: T2.\n- [x] T2")
        graph["private_extra"] = "PRIVATE_SOURCE_TEXT"
        before = copy.deepcopy([markers, graph])
        first = explain(markers, graph)
        self.assertEqual([markers, graph], before)
        self.assertNotIn("PRIVATE_SOURCE_TEXT", repr(first))
        self.assertEqual(first, explain(dict(reversed(list(markers.items()))), graph))


if __name__ == "__main__":
    unittest.main()
