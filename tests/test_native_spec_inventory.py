import unittest
from tools.native_spec_inventory import task_inventory, parse_museum, parse_compliance, parse_signed_clauses, continuity, task_marker_observations, task_requirement_link_observations


class InventoryTests(unittest.TestCase):
    def test_tasks_keep_checked_separate(self):
        self.assertEqual(task_inventory("- [x] T001 Done\n  - [ ] T001a Child\n"),
                         {"T001":"checked_unverified","T001a":"open"})
    def test_duplicate(self):
        with self.assertRaises(ValueError):
            task_inventory("- [x] T001 One\n- [ ] T001 Duplicate")
    def test_unparsed(self):
        with self.assertRaises(ValueError):
            task_inventory("- [ ] no ID")
    def test_partial_marker_diagnostic_preserves_duplicates_and_unknowns(self):
        source = "- [x] T001 Done\n- [ ] T002 Open\n- [!] T003 special\n- [x] T004 One\n- [ ] T004 Again\n- [ ] no ID\n"
        result = task_marker_observations(source)
        self.assertEqual(result["tasks"], {"T001":"checked_unverified","T002":"open","T003":"unknown_marker","T004":"unknown_duplicate_id"})
        self.assertEqual(result["marker_occurrences"], 6)
        self.assertEqual(result["duplicate_ids"]["T004"], [{"line":4,"marker":"x"},{"line":5,"marker":" "}])
        self.assertEqual(result["unparsed_markers"], [{"line":6,"marker":" "}])
        self.assertFalse(result["actual_acceptance_verified"])
        with self.assertRaises(ValueError):
            task_inventory(source)

    def test_partial_marker_counts_agree_with_strict_valid_board(self):
        source = "- [ ] T001 Open\n  * [X] T001a Child\n"
        self.assertEqual(task_marker_observations(source)["tasks"], task_inventory(source))

    def test_partial_marker_no_cross_line_id(self):
        source = "- [ ]\nT001 unrelated line\n- [~] unknown\n"
        observed = task_marker_observations(source)
        self.assertEqual(observed["tasks"], {})
        self.assertEqual(observed["marker_occurrences"], 2)
        self.assertEqual(len(observed["unparsed_markers"]), 2)

    def test_literal_links_only_exact_same_line_same_spec(self):
        board = "- [x] T001 FR-001, MC-R002, FR-001\n- [ ] T002 FR-001-2\n- [ ] T003 not specified\n  FR-001\n- [ ] T004 AT-1 other AT-99\n"
        result = task_requirement_link_observations(board, ["FR-001", "MC-R002", "AT-1"])
        links = result["task_links"]
        self.assertEqual(links["T001"]["matched_requirement_ids"], ["FR-001", "MC-R002"])
        self.assertEqual(links["T001"]["task_marker_state"], "checked_unverified")
        self.assertEqual(links["T002"]["unresolved_requirement_ids"], ["FR-001-2"])
        self.assertEqual(links["T003"]["link_state"], "unknown_unspecified_literal_reference")
        self.assertEqual(links["T004"]["link_state"], "partial_literal_reference")
        self.assertEqual(links["T004"]["unresolved_requirement_ids"], ["AT-99"])
        self.assertFalse(result["actual_acceptance_verified"])

    def test_literal_links_duplicate_unknown_no_shortcut(self):
        result = task_requirement_link_observations("- [ ] T001 FR-1\n- [x] T001 FR-2\n- [ ] T002 FR-2\n- [ ] no ID FR-1", ["FR-1", "FR-2"], ["FR-2"])
        self.assertEqual(result["task_links"]["T001"]["link_state"], "unknown_duplicate_task_identity")
        self.assertEqual(result["task_links"]["T001"]["matched_requirement_ids"], [])
        self.assertEqual(result["task_links"]["T002"]["link_state"], "unknown_unmatched_literal_reference")
        self.assertEqual(result["requirements_without_literal_task_reference"], ["FR-1","FR-2"])
        self.assertEqual(len(result["unparsed_markers"]), 1)

    def test_literal_links_boundaries_no_range_or_own_id(self):
        result = task_requirement_link_observations("- [ ] FR-1 XFR-1 FR-1x FR-1_extra FR-1-3\n- [ ] T1 FR-1–FR-3", ["FR-1","FR-2","FR-3"])
        self.assertEqual(result["task_links"]["FR-1"]["matched_requirement_ids"], [])
        self.assertEqual(result["task_links"]["T1"]["matched_requirement_ids"], ["FR-1","FR-3"])
        self.assertEqual(result["requirements_without_literal_task_reference"], ["FR-2"])

    def test_invalid_requirement_inventory_rejected(self):
        for definitions, ambiguous in [(["FR-1","FR-1"], []), (["unsupported"], []), (["FR-1"], ["FR-2"])]:
            with self.assertRaises(ValueError):
                task_requirement_link_observations("- [ ] T001 FR-1", definitions, ambiguous)

    def test_nested_lost(self):
        old = {"project":"p","packages":{"a":{"tasks":{"T001":"open","T001a":"open"},"requirements":None}}}
        new = {"project":"p","packages":{"a":{"tasks":{"T001":"open"},"requirements":None}}}
        self.assertEqual(continuity(old,new), ["a/tasks/T001a: missing"])
    def test_package_lost(self):
        old = {"project":"p","packages":{"a":{"tasks":{},"requirements":{}}}}
        self.assertEqual(continuity(old,{"project":"p","packages":{}}), ["a: package disappeared"])
    def test_requirement_lost(self):
        old={"project":"p","packages":{"a":{"tasks":{},"requirements":{"FR-1":"open"}}}}
        new={"project":"p","packages":{"a":{"tasks":{},"requirements":{}}}}
        self.assertEqual(continuity(old,new),["a/requirements/FR-1: missing"])
    def test_compliance_definitions(self):
        self.assertEqual(parse_compliance("- FR-001: A\n- AT-001: B"),["AT-001","FR-001"])
        with self.assertRaises(ValueError):
            parse_compliance("- FR-001: A")
    def test_signed_crosswalk_difference_is_visible(self):
        ids = [f"1.{i}" for i in range(1,125)]
        checklist = "\n".join(f"| {i} | x |" for i in ids)
        crosswalk = "Пункт договора;other\n" + "\n".join(f"{i};x" for i in ids + ["10"])
        observed, comparison = parse_signed_clauses(checklist, crosswalk)
        self.assertEqual(len(observed), 124)
        self.assertEqual(comparison["crosswalk_only"], ["10"])
        self.assertTrue(comparison["reconciliation_required"])
        with self.assertRaises(ValueError):
            parse_signed_clauses(checklist.replace("| 1.124 | x |", ""), crosswalk)

    def test_museum_exact_and_status(self):
        ids=[f"TZ-{i:03d}" for i in range(1,326)]
        registry="ID^Фактически готово\n"+"\n".join(f"{i}^Да" for i in ids)
        spec=" ".join(ids)
        acceptance="\n".join(f"| {i} | P1 | Да | x |" for i in ids)
        self.assertEqual(len(parse_museum(registry,spec,acceptance)),325)
        with self.assertRaises(ValueError):
            parse_museum(registry,spec,acceptance.replace("Да","Нет",1))
        with self.assertRaises(ValueError):
            parse_museum(registry,spec.replace("TZ-325",""),acceptance)
        with self.assertRaises(ValueError):
            parse_museum(registry,spec,acceptance+"\n| TZ-001 | P1 | Да | x |")


if __name__ == "__main__":
    unittest.main()
