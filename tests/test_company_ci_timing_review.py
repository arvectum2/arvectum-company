"""Synthetic CI timing inputs, no provider access or invoice claims."""
import copy
import unittest

from tools.company_ci_timing_review import duration, inspect_run, review_ci_run_attempts

H = "a" * 40
T0 = "2026-12-25T09:00:00Z"
T35 = "2026-12-25T09:00:35Z"
T58 = "2026-12-25T09:00:58Z"


def run(uid=42, attempt=1, status="completed", conclusion="success"):
    return {"id": uid, "run_attempt": attempt, "head_sha": H,
            "status": status, "conclusion": conclusion}


def job(uid, start=T0, finish=T35, status="completed"):
    return {"id": uid, "started_at": start, "completed_at": finish, "status": status}


def jobs():
    return {"total_count": 2, "jobs": [job(11), job(12, finish=T58)]}


class TimingReviewTests(unittest.TestCase):
    def test_distinguish_wall_span_sum_and_overlap(self):
        r = inspect_run(run(), jobs(), {"run_duration_ms": 60000,
                                        "billable": {"UBUNTU": {"total_ms": 0}}})
        self.assertEqual(r["provider_run_duration_seconds"], 60)
        self.assertEqual(r["observed_job_span_seconds"], 58)
        self.assertEqual(r["sum_job_seconds"], 93)
        self.assertEqual(r["peak_overlapping_job_intervals"], 2)
        self.assertEqual(r["api_reported_billable_ms"], 0)
        self.assertFalse(r["actual_invoice_charge_verified"])
        self.assertFalse(r["provider_receipt_authenticated"])

    def test_sequential_jobs_are_not_parallel(self):
        d = {"total_count": 3, "jobs": [job(1), job(2, T35, T58),
              job(3, T58, "2026-12-25T09:01:15Z")]}
        r = inspect_run(run(), d)
        self.assertEqual(r["job_count_observed"], 3)
        self.assertEqual(r["peak_overlapping_job_intervals"], 1)
        self.assertEqual(r["sum_job_seconds"], 75)
        self.assertEqual(r["observed_job_span_seconds"], 75)
        self.assertIsNone(r["provider_run_duration_seconds"])

    def test_gap_between_jobs_not_job_seconds(self):
        d = {"total_count": 2, "jobs": [job(1), job(2, "2026-12-25T09:01:00Z",
                                                    "2026-12-25T09:02:00Z")]}
        r = inspect_run(run(), d)
        self.assertEqual(r["sum_job_seconds"], 95)
        self.assertEqual(r["observed_job_span_seconds"], 120)
        self.assertEqual(r["peak_overlapping_job_intervals"], 1)

    def test_incomplete_or_unverified_job_list(self):
        for d in ({"total_count": 3, "jobs": jobs()["jobs"]},
                  {"jobs": jobs()["jobs"]}, {"total_count": True, "jobs": jobs()["jobs"]}):
            r = inspect_run(run(), d)
            self.assertEqual(r["job_count_observed"], 2)
            self.assertEqual(r["timed_job_count_observed"], 2)
            self.assertFalse(r["job_list_complete"])
            for name in ("sum_job_seconds", "observed_job_span_seconds", "peak_overlapping_job_intervals"):
                self.assertIsNone(r[name])

    def test_missing_jobs_vs_explicit_empty(self):
        missing = inspect_run(run())
        self.assertIsNone(missing["job_count_observed"])
        self.assertIsNone(missing["sum_job_seconds"])
        empty = inspect_run(run(), {"jobs": [], "total_count": 0})
        self.assertTrue(empty["job_list_complete"])
        self.assertEqual(empty["job_count_observed"], 0)
        self.assertEqual(empty["sum_job_seconds"], 0)
        self.assertEqual(empty["peak_overlapping_job_intervals"], 0)
        self.assertIsNone(empty["observed_job_span_seconds"])

    def test_nonterminal_or_missing_job_dates_not_final(self):
        for d in ({**job(11), "status":"in_progress"}, job(11, finish=None),
                  job(11, start="2026-02-30T00:00:00Z"),
                  job(11, start=T35, finish=T0), job(11, start="2026-12-25T09:00:00")):
            r = inspect_run(run(), {"total_count": 1, "jobs": [d]})
            self.assertTrue(r["job_list_complete"])
            self.assertFalse(r["completed_job_timing_complete"])
            self.assertIsNone(r["sum_job_seconds"])
            self.assertIsNone(r["peak_overlapping_job_intervals"])

    def test_pending_run_with_timed_jobs_no_final_metrics(self):
        r = inspect_run(run(status="in_progress", conclusion=None), jobs(),
                        {"run_duration_ms": 60000})
        self.assertIsNone(r["conclusion"])
        self.assertIsNone(r["provider_run_duration_seconds"])
        self.assertIsNone(r["sum_job_seconds"])
        self.assertIsNone(r["peak_overlapping_job_intervals"])

    def test_zero_interval_does_not_inflate_peak(self):
        d = {"total_count": 2, "jobs": [job(1, T0, T0), job(2, T0, T35)]}
        r = inspect_run(run(), d)
        self.assertEqual(r["sum_job_seconds"], 35)
        self.assertEqual(r["peak_overlapping_job_intervals"], 1)

    def test_offsets_and_invalid_dates(self):
        self.assertEqual(duration("2026-12-25T12:00:00+03:00", T35), 35)
        for a,b in ((None,T35),(T35,T0),("2026-02-30T00:00:00Z",T35),
                    ("2026-12-25T09:00:00",T35),(T0,"2026-12-27T09:00:00Z")):
            self.assertIsNone(duration(a,b))

    def test_provider_unknown_and_partial_billable_not_zero(self):
        for t in (None, {}, {"run_duration_ms": -1}, {"run_duration_ms": True},
                  {"billable": {"A": {"total_ms": 0}, "B": {}}}):
            r = inspect_run(run(), jobs(), t)
            self.assertIsNone(r["provider_run_duration_seconds"])
            self.assertIsNone(r["api_reported_billable_ms"])
        r = inspect_run(run(), jobs(), {"run_duration_ms": 0, "billable": {"A": {"total_ms": 0}}})
        self.assertEqual(r["provider_run_duration_seconds"], 0)
        self.assertEqual(r["api_reported_billable_ms"], 0)

    def test_duplicate_and_other_run_job_rejected(self):
        for d in ({"jobs": [job(1), job(1)], "total_count": 2},
                  {"jobs": [dict(job(1), run_id=43)], "total_count": 1},
                  {"jobs": [dict(job(1), run_attempt=2)], "total_count": 1}):
            with self.assertRaises(ValueError):
                inspect_run(run(), d)

    def test_identity_and_shape_rejected(self):
        for r in (dict(run(), id=True), dict(run(), head_sha="a"*39),
                  dict(run(), run_attempt=0), dict(run(), status="invented")):
            with self.assertRaises(ValueError):
                inspect_run(r, jobs())
        with self.assertRaises(ValueError):
            inspect_run(run(), {"jobs":"bad"})
        with self.assertRaises(ValueError):
            inspect_run(run(), jobs(), "bad")

    def test_summary_counts_failure_unknown_pending_and_known_samples(self):
        rows = [{"run":run(1), "jobs":jobs(), "timing":{"run_duration_ms":60000}},
                {"run":run(2, conclusion="failure"), "jobs":jobs()},
                {"run":run(3, conclusion=None)}, {"run":run(4,status="queued",conclusion=None)}]
        s = review_ci_run_attempts(rows)
        self.assertEqual(s["run_attempt_count"], 4)
        self.assertEqual(s["completed_run_attempt_count"], 3)
        self.assertEqual(s["completed_non_success_count"], 1)
        self.assertEqual(s["completed_unknown_conclusion_count"], 1)
        self.assertEqual(s["timing_summary"]["provider_run_duration_seconds"],
                         {"known_run_attempts":1, "median":60, "max":60})
        self.assertEqual(s["timing_summary"]["sum_job_seconds"],
                         {"known_run_attempts":2, "median":93, "max":93})
        self.assertFalse(s["actual_savings_verified"])
        self.assertFalse(s["workflow_runs_triggered"])

    def test_empty_sample_and_duplicate_attempt(self):
        empty = review_ci_run_attempts([])
        self.assertEqual(empty["timing_summary"]["sum_job_seconds"],
                         {"known_run_attempts":0, "median":None, "max":None})
        with self.assertRaises(ValueError):
            review_ci_run_attempts([{"run":run()}, {"run":run()}])
        with self.assertRaises(ValueError):
            review_ci_run_attempts([{"run":run()}, {"run":dict(run(attempt=2), head_sha="b"*40)}])
        self.assertEqual(review_ci_run_attempts([{"run":run()}, {"run":run(attempt=2)}])["run_attempt_count"], 2)

    def test_order_invariant_no_mutation(self):
        rows = [{"run":run(2), "jobs":jobs()}, {"run":run(1)}]
        before = copy.deepcopy(rows)
        self.assertEqual(review_ci_run_attempts(rows), review_ci_run_attempts(list(reversed(rows))))
        self.assertEqual(rows, before)


if __name__ == "__main__":
    unittest.main()
