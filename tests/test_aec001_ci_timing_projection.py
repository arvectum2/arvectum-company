"""Synthetic fixtures only: no Git, live workflow or provider usage."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import importlib.util
from pathlib import Path
import random
import unittest

PATH = Path(__file__).resolve().parents[1] / "tools" / "aec001_ci_timing_projection.py"
SPEC = importlib.util.spec_from_file_location("timing_projection", PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def time_at(ms):
    value = datetime(2026, 12, 27, tzinfo=timezone.utc) + timedelta(milliseconds=ms)
    return value.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def fixture(*windows, provider=None):
    return {
        "run_id": 71,
        "run_attempt": 2,
        "status": "completed",
        "total_count": len(windows),
        "run_duration_ms": provider,
        "jobs": [
            {
                "id": num, "run_id": 71, "run_attempt": 2, "status": "completed",
                "started_at": time_at(start), "completed_at": time_at(finish),
            }
            for num, (start, finish) in enumerate(windows, 1)
        ],
    }


class ProjectionTests(unittest.TestCase):
    def test_sequential_jobs_are_not_parallel(self):
        actual = MODULE.project_attempt(fixture((0, 10), (10, 20), (22, 32), provider=50))
        self.assertEqual(actual["job_count"], 3)
        self.assertEqual(actual["peak_concurrent_jobs"], 1)
        self.assertEqual(actual["sum_job_duration_ms"], 30)
        self.assertEqual(actual["job_window_span_ms"], 32)
        self.assertEqual(actual["provider_run_duration_ms"], 50)

    def test_nested_overlap_and_unordered_jobs(self):
        actual = MODULE.project_attempt(fixture((2, 8), (4, 6), (0, 9), (9, 10)))
        self.assertEqual(actual["peak_concurrent_jobs"], 3)
        self.assertEqual(actual["sum_job_duration_ms"], 18)
        self.assertEqual(actual["job_window_span_ms"], 10)

    def test_zero_length_does_not_raise_peak(self):
        self.assertEqual(MODULE.project_attempt(fixture((0, 0), (2, 2)))["peak_concurrent_jobs"], 0)
        self.assertEqual(MODULE.project_attempt(fixture((0, 3), (2, 2)))["peak_concurrent_jobs"], 1)

    def test_provider_unknown_is_not_zero(self):
        self.assertIsNone(MODULE.project_attempt(fixture((0, 1)))["provider_run_duration_ms"])
        self.assertEqual(MODULE.project_attempt(fixture((0, 1), provider=0))["provider_run_duration_ms"], 0)

    def test_duration_matches_across_calendar_boundary(self):
        source = fixture((0, 1))
        source["jobs"][0]["started_at"] = "2026-12-26T23:59:59.999Z"
        source["jobs"][0]["completed_at"] = "2026-12-27T00:00:00Z"
        self.assertEqual(MODULE.project_attempt(source)["sum_job_duration_ms"], 1)

    def test_invalid_attempts_rejected(self):
        invalid = [
            None, [], fixture(), fixture(*([(0, 1)] * 101)),
            dict(fixture((0, 1)), total_count=2),
            dict(fixture((0, 1)), total_count=True),
            dict(fixture((0, 1)), status="in_progress"),
            dict(fixture((0, 1)), run_attempt=0),
            dict(fixture((0, 1)), run_id=True),
            dict(fixture((0, 1)), run_duration_ms=False),
            dict(fixture((0, 1)), run_duration_ms=-1),
            dict(fixture((0, 1)), run_duration_ms=86_400_001),
        ]
        for i, source in enumerate(invalid):
            with self.subTest(i=i), self.assertRaises(ValueError):
                MODULE.project_attempt(source)

    def test_invalid_jobs_rejected(self):
        invalid = {
            "id": (0, True, 1), "run_id": (True, 72), "run_attempt": (True, 1),
            "status": ("in_progress", None),
            "started_at": ("2026-12-27", "2026-02-30T00:00:00Z", "2026-12-27T00:00:00.0001Z",
                           "2026-12-27T00:00:00+00:00", time_at(99)),
            "completed_at": ("2026-12-28T00:00:00.010Z", None),
        }
        for field, values in invalid.items():
            for value in values:
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    source = fixture((0, 2), (3, 5))
                    source["jobs"][1][field] = value
                    MODULE.project_attempt(source)
        source = fixture((0, 2))
        del source["jobs"][0]["run_attempt"]
        with self.assertRaises(ValueError):
            MODULE.project_attempt(source)

    def test_reports_no_raw_job_labels_and_does_not_mutate_input(self):
        source = fixture((0, 5))
        source["jobs"][0]["name"] = "fixture-label-that-must-not-leak"
        before = deepcopy(source)
        actual = MODULE.project_attempt(source)
        self.assertEqual(source, before)
        self.assertEqual(set(actual), {
            "schema", "run_id", "run_attempt", "job_count", "peak_concurrent_jobs",
            "sum_job_duration_ms", "job_window_span_ms", "provider_run_duration_ms",
        })

    def test_sweep_matches_independent_brute_force_oracle(self):
        rng = random.Random(4701)
        for case in range(320):
            windows = [(start := rng.randrange(20), rng.randrange(start, 21))
                       for _ in range(rng.randrange(1, 15))]
            with self.subTest(case=case):
                actual = MODULE.project_attempt(fixture(*windows))
                self.assertEqual(actual["peak_concurrent_jobs"],
                                 max(sum(start <= t < end for start, end in windows) for t in range(21)))
                self.assertEqual(actual["sum_job_duration_ms"], sum(end - start for start, end in windows))
                self.assertEqual(actual["job_window_span_ms"],
                                 max(end for _, end in windows) - min(start for start, _ in windows))


if __name__ == "__main__":
    unittest.main()
