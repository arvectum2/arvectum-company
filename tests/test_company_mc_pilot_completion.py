"""Synthetic receipt metadata only; nothing reads a real report or directory."""
from copy import deepcopy
import itertools
import json
import unittest

from tools.company_mc_pilot_completion import select_latest_supplied_completion


PINS = {"inventory": "1" * 64, "base_report": "2" * 64, "config": "3" * 64}
TODAY = "2026-01-02T06:15:00.000000Z"
NOW = "2026-01-02T06:35:00.000000Z"
PRIVATE = "/private/fixture/never-copy"
FLAGS = ("remote_current_verified", "actual_acceptance_verified", "execution_authorized")


def stamp(day=2, hour=6, minute=20, micros=0):
    return f"2026-01-{day:02d}T{hour:02d}:{minute:02d}:00.{micros:06d}Z"


def completion(*, day=2, hour=6, minute=20, micros=0, digest="a"):
    prepared = stamp(day, hour, minute, micros)
    return dict(schema="company.mc.pilot-run-receipt/1", status="complete",
        run_name="amc-pilot-" + prepared.replace("-", "").replace(":", "").replace(".", ""),
        receipt_sha256=digest * 64, assessed_at=prepared, prepared_at=prepared,
        watch_scanned_at=f"2026-01-{day:02d}T00:01:00+00:00",
        input_sha256=dict(PINS), **{key: False for key in FLAGS})


def select(rows, **override):
    options = dict(expected_input_sha256=PINS, as_of=NOW, required_prepared_not_before=TODAY)
    options.update(override)
    return select_latest_supplied_completion(rows, **options)


class CompletionTests(unittest.TestCase):
    def assert_unknown(self, result, reason):
        self.assertEqual(result["reason"], reason)
        self.assertEqual(result["status"], "unknown")
        self.assertIsNone(result["selected"])
        self.assertEqual(result["scope"], "explicit_validated_completions_only")
        self.assertTrue(all(result[key] is False for key in FLAGS))

    def test_empty(self):
        self.assert_unknown(select([]), "no_supplied_completion")

    def test_latest_only_within_explicit_set_all_orders(self):
        entries = [completion(day=1, digest="b"), completion(micros=12, digest="c"), completion(micros=13, digest="d")]
        before = deepcopy(entries)
        for order in itertools.permutations(entries):
            result = select(order)
            self.assertEqual(result["status"], "fresh")
            self.assertEqual(result["scope"], "explicit_validated_completions_only")
            self.assertEqual(result["selected"], {
                "run_name": entries[2]["run_name"], "receipt_sha256": "d"*64,
                "prepared_at": entries[2]["prepared_at"],
                "watch_scanned_at": "2026-01-02T00:01:00.000000Z",
            })
            self.assertTrue(all(result[key] is False for key in FLAGS))
        self.assertEqual(entries, before)

    def test_previous_cycle_cannot_mask_missing_today_even_with_fresh_source(self):
        entry = completion(day=1)
        entry["watch_scanned_at"] = "2026-01-01T05:15:00Z"
        self.assert_unknown(select([entry]), "no_completion_in_requested_window")

    def test_exact_cycle_floor_and_now_are_inclusive(self):
        self.assertEqual(select([completion(minute=15)])["status"], "fresh")
        self.assertEqual(select([completion(minute=35)])["status"], "fresh")

    def test_future_candidate_even_if_another_is_fresh(self):
        self.assert_unknown(select([completion(), completion(minute=36, digest="b")]), "future_completion")

    def test_source_stale_with_recent_report_no_fallback(self):
        newer = completion(minute=30, digest="b")
        newer["watch_scanned_at"] = "2026-01-01T00:32:00Z"
        self.assert_unknown(select([completion(), newer]), "stale_source_evidence")

    def test_current_age_exact_30_hours_inclusive_with_microsecond_overage(self):
        entry = completion()
        entry["watch_scanned_at"] = "2026-01-01T00:35:00.000000Z"
        self.assertEqual(select([entry])["status"], "fresh")
        entry["watch_scanned_at"] = "2026-01-01T00:34:59.999999+00:00"
        self.assert_unknown(select([entry]), "stale_source_evidence")

    def test_tainted_metadata_blocks_instead_of_silent_fallback_or_leak(self):
        late = completion(minute=30, digest="b")
        for tweaks in (
            {"status": "incomplete"}, {"schema": "other"},
            {"remote_current_verified": True}, {"actual_acceptance_verified": 0},
            {"execution_authorized": True}, {"run_name": PRIVATE},
            {"receipt_sha256": "A"*64}, {"input_sha256": {**PINS, "base_report": "a"*64}},
            {"input_sha256": {**PINS, "extra": "a"*64}},
            {"local_revision_observations": PRIVATE}, {"report.html": PRIVATE},
            {"prepared_at": "2026-02-30T06:30:00.000000Z"},
            {"assessed_at": stamp(minute=31)}, {"assessed_at": stamp(day=1)},
            {"watch_scanned_at": stamp(minute=31)}, {"watch_scanned_at": "2026-01-01T00:29:59.999999Z"},
            {"watch_scanned_at": "2026-01-02T00:00:00-00:00"},
        ):
            with self.subTest(tweaks=tweaks):
                result = select([completion(), {**late, **tweaks}])
                self.assert_unknown(result, "invalid_or_conflicting_completion")
                self.assertNotIn(PRIVATE, json.dumps(result))

    def test_same_run_replay_is_idempotent_but_conflict_is_unknown(self):
        entry = completion()
        self.assertEqual(select([entry, deepcopy(entry)]), select([entry]))
        conflicting_digest = completion(digest="b")
        conflicting_time = {**entry, "assessed_at": stamp(minute=19)}
        for other in (conflicting_digest, conflicting_time):
            for rows in ([entry, other], [other, entry]):
                self.assert_unknown(select(rows), "invalid_or_conflicting_completion")

    def test_one_digest_cannot_identify_two_distinct_runs(self):
        older = completion(minute=15, digest="b")
        newer = completion(minute=28, digest="b")
        self.assertNotEqual(older["run_name"], newer["run_name"])
        for rows in ([older, newer], [newer, older]):
            self.assert_unknown(select(rows), "invalid_or_conflicting_completion")
        # An exact digest replay for its original run remains idempotent.
        self.assertEqual(select([older, deepcopy(older)]), select([older]))

    def test_invalid_context_and_bounded_input(self):
        for rows, tweaks in (
            (None, {}), (iter([completion()]), {}), ([completion()]*1001, {}),
            ([], {"as_of": None}), ([], {"required_prepared_not_before": None}),
            ([], {"required_prepared_not_before": stamp(minute=36)}),
            ([], {"expected_input_sha256": {}}), ([], {"as_of": "2026-01-02T06:35:00Z"}),
        ):
            with self.subTest(tweaks=tweaks, rows_type=type(rows).__name__):
                self.assert_unknown(select(rows, **tweaks), "invalid_selection_context")
        self.assertEqual(select([completion()] * 1000)["status"], "fresh")

    def test_pinned_real_runner_prepare_receipt_contract_in_memory(self):
        from test_company_mc_pilot_runner import NOW as PREPARED, build, digest, fixture
        raws, pins = fixture()
        run_name, files = build(raws, pins)
        receipt = json.loads(files["receipt.json"])
        self.assertEqual(receipt["run_name"], run_name)
        # Synthetic fixture proves byte binding; real callers need their own
        # separately authorized stable reads, output checks and receipt pin.
        for leaf in ("report-input.json", "report.html"):
            self.assertEqual(receipt["outputs"][leaf],
                             {"sha256": digest(files[leaf]), "bytes": len(files[leaf])})
        allowed = ("schema", "status", "run_name", "assessed_at", "prepared_at",
                   "watch_scanned_at", "input_sha256", *FLAGS)
        projection = {key: receipt[key] for key in allowed}
        projection["receipt_sha256"] = digest(files["receipt.json"])
        as_of = PREPARED.isoformat(timespec="microseconds").replace("+00:00", "Z")
        result = select([projection], expected_input_sha256=pins, as_of=as_of,
                        required_prepared_not_before=as_of)
        self.assertEqual(result["status"], "fresh")
        self.assertEqual(result["selected"]["run_name"], run_name)
        self.assertEqual(result["selected"]["receipt_sha256"], projection["receipt_sha256"])
        self.assertNotIn("local_revision_observations", json.dumps(result))
        self.assertTrue(all(result[key] is False for key in FLAGS))


if __name__ == "__main__":
    unittest.main()
