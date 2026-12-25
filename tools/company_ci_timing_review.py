"""Pure review of supplied CI run/job metadata (AEC-001-084/086/089).

No fetching, CLI, provider calls, storage, invoice or savings claim.
"""
from datetime import datetime
import re
from statistics import median

MAX_JOBS = 100
MAX_RUN_ATTEMPTS = 100
_TERMINAL_CONCLUSIONS = {"success", "failure", "cancelled", "timed_out",
                         "action_required", "neutral", "skipped", "stale", "startup_failure"}
_STATUSES = {"completed", "queued", "in_progress", "requested", "waiting", "pending"}
_METRICS = ("provider_run_duration_seconds", "observed_job_span_seconds",
            "sum_job_seconds", "peak_overlapping_job_intervals")


def _interval(start, finish):
    if not isinstance(start, str) or not isinstance(finish, str):
        return None
    try:
        a = datetime.fromisoformat(start.replace("Z", "+00:00"))
        b = datetime.fromisoformat(finish.replace("Z", "+00:00"))
        if a.tzinfo is None or b.tzinfo is None or not 0 <= (b-a).total_seconds() <= 86400:
            return None
        return a, b
    except (ValueError, OverflowError):
        return None


def duration(start, finish):
    """Duration of explicit offset-aware endpoints within the original 24h scope."""
    span = _interval(start, finish)
    return round((span[1]-span[0]).total_seconds(), 3) if span else None


def _positive(value):
    return type(value) is int and value > 0


def _nonnegative(value):
    return type(value) is int and value >= 0


def _peak(intervals):
    events = []
    for a, b in intervals:
        if a < b:  # Half-open intervals; zero-duration records add no overlap.
            events.extend(((a, 1), (b, -1)))
    active = peak = 0
    for _, delta in sorted(events):  # End before start at the same instant.
        active += delta
        peak = max(peak, active)
    return peak


def _provider_metrics(timing, completed, issues):
    wall = billable = None
    if timing is not None and not isinstance(timing, dict):
        raise ValueError("invalid timing metadata")
    if not completed:
        return wall, billable
    ms = (timing or {}).get("run_duration_ms")
    if _nonnegative(ms) and ms <= 86400000:
        wall = ms / 1000
    else:
        issues.append("provider_duration_unknown")
    raw = (timing or {}).get("billable")
    if isinstance(raw, dict) and raw and all(
        isinstance(x, dict) and _nonnegative(x.get("total_ms")) for x in raw.values()
    ):
        billable = sum(x["total_ms"] for x in raw.values())
    else:
        issues.append("provider_billable_ms_unknown")
    return wall, billable


def inspect_run(run, job_report=None, timing=None):
    """Inspect one supplied run attempt; unknown timing remains null."""
    if (not isinstance(run, dict) or not _positive(run.get("id"))
        or not _positive(run.get("run_attempt"))
        or not isinstance(run.get("head_sha"), str)
        or not re.fullmatch(r"[0-9a-f]{40}", run["head_sha"])
        or not isinstance(run.get("status"), str) or run["status"] not in _STATUSES):
        raise ValueError("invalid run identity/status")
    if job_report is not None and not isinstance(job_report, dict):
        raise ValueError("invalid job metadata")
    completed = run["status"] == "completed"
    raw_conclusion = run.get("conclusion")
    conclusion = raw_conclusion if (completed and isinstance(raw_conclusion, str)
                                    and raw_conclusion in _TERMINAL_CONCLUSIONS) else None
    issues = []
    if not completed:
        issues.append("run_not_completed")
    elif conclusion is None:
        issues.append("completed_conclusion_unknown")
    wall, billable = _provider_metrics(timing, completed, issues)
    jobs = (job_report or {}).get("jobs")
    declared = (job_report or {}).get("total_count")
    job_count = timed_count = None
    list_complete = timing_complete = False
    intervals = []
    if jobs is None:
        issues.append("jobs_unknown")
    elif not isinstance(jobs, list):
        raise ValueError("invalid jobs list")
    else:
        job_count = len(jobs)
        if job_count > MAX_JOBS:
            issues.append("jobs_outside_bounded_scope")
        else:
            list_complete = _nonnegative(declared) and declared == job_count
            if not list_complete:
                issues.append("job_list_completeness_unknown")
            seen = set()
            for job in jobs:
                if not isinstance(job, dict) or not _positive(job.get("id")) or job["id"] in seen:
                    raise ValueError("invalid or duplicate job identity")
                seen.add(job["id"])
                for field, expected in (("run_id", run["id"]), ("run_attempt", run["run_attempt"])):
                    if field in job and (not _positive(job[field]) or job[field] != expected):
                        raise ValueError("job belongs to different run attempt")
                span = _interval(job.get("started_at"), job.get("completed_at"))
                if job.get("status") == "completed" and span is not None:
                    intervals.append(span)
            timed_count = len(intervals)
            timing_complete = completed and list_complete and timed_count == job_count
            if timed_count != job_count:
                issues.append("job_timing_incomplete")
    job_span = job_sum = peak = None
    if timing_complete:
        job_sum = round(sum((b-a).total_seconds() for a, b in intervals), 3)
        job_span = (round((max(b for _, b in intervals) - min(a for a, _ in intervals)).total_seconds(), 3)
                    if intervals else None)
        peak = _peak(intervals)
    return {
        "run_id": run["id"], "run_attempt": run["run_attempt"], "head_sha": run["head_sha"],
        "status": run["status"], "conclusion": conclusion,
        "declared_job_count": declared if _nonnegative(declared) else None,
        "job_count_observed": job_count, "timed_job_count_observed": timed_count,
        "job_list_complete": list_complete, "completed_job_timing_complete": timing_complete,
        "provider_run_duration_seconds": wall, "observed_job_span_seconds": job_span,
        "sum_job_seconds": job_sum, "peak_overlapping_job_intervals": peak,
        "api_reported_billable_ms": billable, "timing_issues": issues,
        "provider_receipt_authenticated": False, "actual_invoice_charge_verified": False,
    }


def review_ci_run_attempts(records):
    """Summarize known samples only; never count missing timing as zero."""
    if not isinstance(records, list) or not len(records) <= MAX_RUN_ATTEMPTS:
        raise ValueError("explicit bounded list of run attempts required")
    rows, seen, hashes = [], set(), {}
    for item in records:
        if not isinstance(item, dict) or "run" not in item or not set(item) <= {"run", "jobs", "timing"}:
            raise ValueError("invalid run attempt input")
        row = inspect_run(item["run"], item.get("jobs"), item.get("timing"))
        key = (row["run_id"], row["run_attempt"])
        if key in seen or (row["run_id"] in hashes and hashes[row["run_id"]] != row["head_sha"]):
            raise ValueError("duplicate or conflicting run attempt")
        seen.add(key)
        hashes[row["run_id"]] = row["head_sha"]
        rows.append(row)
    rows.sort(key=lambda x: (x["run_id"], x["run_attempt"]))
    completed = [r for r in rows if r["status"] == "completed"]
    known_conclusions = [r for r in completed if r["conclusion"] is not None]
    summary = {}
    for name in _METRICS:
        vals = [r[name] for r in completed if r[name] is not None]
        summary[name] = {"known_run_attempts": len(vals), "median": median(vals) if vals else None,
                         "max": max(vals) if vals else None}
    return {"schema": "company.ci.supplied-timing-review/1", "run_attempt_count": len(rows),
            "completed_run_attempt_count": len(completed),
            "completed_non_success_count": sum(r["conclusion"] != "success" for r in known_conclusions),
            "completed_unknown_conclusion_count": len(completed) - len(known_conclusions),
            "timing_summary": summary, "runs": rows,
            "receipt_authentication_verified": False, "actual_invoice_charge_verified": False,
            "actual_savings_verified": False, "workflow_runs_triggered": False}
