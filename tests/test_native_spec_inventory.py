import unittest
from tools.native_spec_inventory import task_inventory, parse_museum, parse_compliance, parse_signed_clauses, continuity, task_marker_observations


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
