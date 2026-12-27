import unittest
from tools.company_mc_native_dependency_chain import review_supplied_board as review, review_native_dependency_chain
from tools.native_spec_inventory import task_marker_observations, task_dependency_observations


def rows(report):
    return {x["task_id"]:x for x in report["rows"]}


class NativeDependencyChainTests(unittest.TestCase):
    def test_diamond_deduplication_and_no_acceptance_promotion(self):
        report=review("- [ ] T1 Dependencies: none.\n- [x] T2 Dependencies: T1.\n"
                     "- [ ] T3 Dependencies: T1.\n- [ ] T4 Dependencies: T2, T3.")
        t4=rows(report)["T4"]
        self.assertEqual(t4["observed_reachable_prerequisite_ids"],["T1","T2","T3"])
        self.assertEqual(t4["source_marker_prerequisites"],{"open_marker_ids":["T1","T3"],"checked_unverified_marker_ids":["T2"],"unknown_marker_ids":[]})
        self.assertEqual(t4["structural_observation"],"NO_CYCLE_IN_DECLARED_REACHABLE_CHAIN")
        self.assertEqual(t4["actual_readiness"],"NOT_ASSESSED")
        self.assertFalse(report["execution_authorized"])
        self.assertFalse(report["actual_acceptance_verified"])

    def test_cycle_components_only_with_observed_paths(self):
        report=review("- [ ] T1 Dependencies: T2, T5.\n- [x] T2 Dependencies: T3.\n"
                     "- [ ] T3 Dependencies: T2.\n- [ ] T4 Dependencies: T4.\n"
                     "- [ ] T5 Dependencies: none.")
        self.assertEqual(report["observed_cycle_components"],[["T2","T3"],["T4"]])
        self.assertEqual(report["explicit_self_reference_ids"],["T4"])
        self.assertEqual(report["observed_literal_edge_count"],4)
        self.assertEqual(rows(report)["T1"]["structural_observation"],"REACHES_OBSERVED_LITERAL_CYCLE")
        self.assertEqual(rows(report)["T1"]["observed_cycle_ids"],["T2","T3"])
        self.assertEqual(rows(report)["T2"]["structural_observation"],"OBSERVED_LITERAL_CYCLE")
        self.assertEqual(rows(report)["T4"]["structural_observation"],"OBSERVED_LITERAL_CYCLE")
        self.assertEqual(rows(report)["T5"]["observed_cycle_ids"],[])

    def test_unknown_transitive_chain_and_duplicate_target(self):
        report=review("- [ ] T1 Dependencies: T2.\n- [ ] T2 Dependencies: T3, T99.\n"
                     "- [ ] T3 Dependencies: T4.\n- [ ] T4\n- [x] T4\n- [ ] no id")
        t1=rows(report)["T1"]
        self.assertEqual(t1["observed_reachable_prerequisite_ids"],["T2","T3"])
        self.assertEqual(t1["incomplete_chain_declaration_ids"],["T2","T3"])
        self.assertEqual(t1["structural_observation"],"INCOMPLETE_LITERAL_CHAIN")
        self.assertEqual(report["unparsed_marker_rows"],1)

    def test_missing_graph_null_not_clear(self):
        report=review_native_dependency_chain({"T1":"open"})
        self.assertIsNone(report["observed_cycle_components"])
        self.assertIsNone(rows(report)["T1"]["observed_reachable_prerequisite_ids"])
        self.assertEqual(rows(report)["T1"]["structural_observation"],"INCOMPLETE_LITERAL_CHAIN")

    def test_known_cycle_and_unknown_path_coexist(self):
        report=review("- [ ] T1 Dependencies: T2, T99.\n- [ ] T2 Dependencies: T1.")
        self.assertEqual(report["observed_cycle_components"],[["T1","T2"]])
        self.assertEqual(rows(report)["T2"]["incomplete_chain_declaration_ids"],["T1"])

    def test_upstream_validation_conserved(self):
        text="- [ ] T1 Dependencies: T2.\n- [ ] T2 Dependencies: none."
        graph=task_dependency_observations(text)
        graph["observed_literal_edges"]=[]
        with self.assertRaises(ValueError):
            review_native_dependency_chain(task_marker_observations(text)["tasks"],graph)

    def test_iterative_chain(self):
        n=200
        text="\n".join([f"- [ ] T{i} Dependencies: T{i-1}." for i in range(2,n+1)]+["- [ ] T1 Dependencies: none."])
        report=review(text)
        self.assertEqual(len(rows(report)[f"T{n}"]["observed_reachable_prerequisite_ids"]),n-1)
        self.assertEqual(report["structural_observation_counts"],{"NO_CYCLE_IN_DECLARED_REACHABLE_CHAIN":n})


if __name__=="__main__":
    unittest.main()
