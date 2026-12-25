import copy
import unittest

from tools.company_mc_identity_continuity import compare_source_identity_continuity


def row(source="s1", kind="native", tasks=None, requirements=None,
        unresolved=0, project="p1"):
    return {
        "project_id": project, "source_id": source, "source_kind": kind,
        "task_ids": ["T001"] if tasks is None else tasks,
        "requirement_ids": ["R001"] if requirements is None else requirements,
        "unresolved_markers": unresolved,
    }


def compare(before, after):
    return compare_source_identity_continuity(before, after)


class SourceIdentityContinuityTest(unittest.TestCase):
    def test_unchanged_and_order_independent(self):
        prior = [row(tasks=["T002", "T001"]), row("s2")]
        current = [row("s2"), row(tasks=["T001", "T002"])]
        self.assertEqual(compare(prior, current), compare(current, prior))
        self.assertEqual(compare(prior, current)["status"], "no_identity_loss_detected")

    def test_loss_and_known_empty(self):
        value = compare([row()], [row(tasks=[], requirements=[])])
        self.assertEqual(value["status"], "structural_mismatch")
        result = value["source_results"][0]
        self.assertEqual(result["task_ids"], {
            "before_count": 1, "after_count": 0, "missing_ids": ["T001"]})
        self.assertEqual(result["requirement_ids"]["missing_ids"], ["R001"])

    def test_new_id_does_not_mask_loss(self):
        value = compare([row()], [row(tasks=["T002"])])
        self.assertEqual(value["source_results"][0]["task_ids"]["missing_ids"], ["T001"])

    def test_null_after_is_unknown_not_zero(self):
        current = row()
        current["task_ids"] = None
        value = compare([row()], [current])
        self.assertEqual(value["status"], "incomplete")
        result = value["source_results"][0]
        self.assertIsNone(result["task_ids"]["after_count"])
        self.assertIsNone(result["task_ids"]["missing_ids"])
        self.assertIn("after_task_ids", result["unknown_reasons"])

    def test_null_before_cannot_be_proven_complete_by_later_data(self):
        prior = row()
        prior["requirement_ids"] = None
        result = compare([prior], [row()])
        self.assertEqual(result["status"], "incomplete")
        self.assertIn("before_requirement_ids", result["source_results"][0]["unknown_reasons"])

    def test_retains_legacy_and_history_even_if_native_has_same_ids(self):
        before = [row("s", "historical"), row("s", "legacy")]
        after = [row("s", "native"), row("s", "historical")]
        value = compare(before, after)
        self.assertEqual(value["status"], "structural_mismatch")
        relation = {r["source_kind"]: r["relation"] for r in value["source_results"]}
        self.assertEqual(relation, {"historical": "retained", "legacy": "absent_after",
                                    "native": "added"})

    def test_unknown_markers_block_coverage(self):
        for count in (3, None):
            with self.subTest(count=count):
                value = compare([row(unresolved=count)], [row()])
                self.assertEqual(value["status"], "incomplete")
                self.assertIn("before_unresolved_markers", value["source_results"][0]["unknown_reasons"])
                self.assertEqual(compare([row()], [row(unresolved=count)])["status"], "incomplete")

    def test_addition_and_scoped_ids(self):
        a = row()
        b = row(project="p2")
        value = compare([a], [b, a])
        self.assertEqual(value["status"], "no_identity_loss_detected")
        self.assertEqual([r["relation"] for r in value["source_results"]], ["retained", "added"])

    def test_no_baseline_remains_incomplete(self):
        self.assertEqual(compare([], [row()])["status"], "incomplete")
        self.assertEqual(compare([], [])["status"], "incomplete")
        self.assertTrue(compare([], [])["baseline_empty"])

    def test_mismatch_and_unknown_remain_visible(self):
        value = compare([row(), row("s2", unresolved=1)],
                        [row(tasks=[]), row("s2", unresolved=1)])
        self.assertEqual(value["status"], "structural_mismatch")
        self.assertIn("after_unresolved_markers", value["source_results"][1]["unknown_reasons"])

    def test_malformed_rows_fail(self):
        for replacement in (None, {}, [None], [row(), row()]):
            with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                compare(replacement, [row()])
        for field, values in {
            "project_id": ("", "p1 ", 1),
            "source_id": ("", [], None),
            "source_kind": ("other", [], None),
            "task_ids": ("T1", [1], ["T1", "T1"]),
            "requirement_ids": ({}, [" "], ["R1", "R1"]),
            "unresolved_markers": (-1, True, "1", 0.0),
        }.items():
            for value in values:
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    malformed = row()
                    malformed[field] = value
                    compare([row()], [malformed])
        invalid = row()
        invalid["verified"] = True
        with self.assertRaises(ValueError):
            compare([row()], [invalid])

    def test_read_only_and_no_authority_claim(self):
        before, after = [row()], [row(tasks=["T001", "T002"])]
        original = copy.deepcopy([before, after])
        value = compare(before, after)
        self.assertEqual([before, after], original)
        self.assertFalse(value["complete_company_coverage"])
        self.assertFalse(value["actual_acceptance_verified"])


if __name__ == "__main__":
    unittest.main()
