"""Project CI job timing from one explicitly supplied, complete attempt.

This module does not acquire evidence, authenticate it, run CI or estimate costs.
"""
from collections import Counter
from datetime import datetime
import re

_MAX_JOBS = 100
_MAX_DURATION_MS = 86_400_000
_UTC_TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,3})?Z")


def _instant(value):
    if not isinstance(value, str) or not _UTC_TIME.fullmatch(value):
        raise ValueError("expected UTC timestamp with millisecond precision or coarser")
    return datetime.fromisoformat(value.removesuffix("Z") + "+00:00")


def _elapsed_ms(start, end):
    delta = end - start
    return (delta.days * 86400 + delta.seconds) * 1000 + delta.microseconds // 1000


def _positive_id(value):
    return type(value) is int and value > 0


def project_attempt(attempt):
    """Return observed timing metrics; raise ValueError on incomplete evidence.

    Job windows are [start, completion); zero-length windows contribute no overlap.
    Provider run duration is separate optional input, not inferred from windows.
    """
    if not isinstance(attempt, dict):
        raise ValueError("expected attempt object")
    run_id = attempt.get("run_id")
    run_attempt = attempt.get("run_attempt")
    if not _positive_id(run_id) or not _positive_id(run_attempt):
        raise ValueError("expected run and attempt identity")
    if attempt.get("status") != "completed":
        raise ValueError("expected completed run attempt")
    jobs = attempt.get("jobs")
    count = attempt.get("total_count")
    if not isinstance(jobs, list) or type(count) is not int or not 1 <= count <= _MAX_JOBS or count != len(jobs):
        raise ValueError("expected one complete non-empty job list")
    provider = attempt.get("run_duration_ms")
    if provider is not None and (type(provider) is not int or not 0 <= provider <= _MAX_DURATION_MS):
        raise ValueError("invalid provider duration")

    seen = set()
    boundaries = Counter()
    starts, finishes = [], []
    sum_job_ms = 0
    for job in jobs:
        if not isinstance(job, dict) or not _positive_id(job.get("id")) or job["id"] in seen:
            raise ValueError("invalid or duplicate job identity")
        if not _positive_id(job.get("run_id")) or not _positive_id(job.get("run_attempt")):
            raise ValueError("missing job run or attempt identity")
        if job["run_id"] != run_id or job["run_attempt"] != run_attempt or job.get("status") != "completed":
            raise ValueError("job does not belong to this completed attempt")
        seen.add(job["id"])
        start, finish = _instant(job.get("started_at")), _instant(job.get("completed_at"))
        interval_ms = _elapsed_ms(start, finish)
        if not 0 <= interval_ms <= _MAX_DURATION_MS:
            raise ValueError("invalid job duration")
        starts.append(start)
        finishes.append(finish)
        sum_job_ms += interval_ms
        if start < finish:
            boundaries[start] += 1
            boundaries[finish] -= 1

    in_progress = peak = 0
    for instant in sorted(boundaries):
        in_progress += boundaries[instant]
        peak = max(peak, in_progress)

    return {
        "schema": "aec001-ci-timing-projection-v1",
        "run_id": run_id,
        "run_attempt": run_attempt,
        "job_count": count,
        "peak_concurrent_jobs": peak,
        "sum_job_duration_ms": sum_job_ms,
        "job_window_span_ms": _elapsed_ms(min(starts), max(finishes)),
        "provider_run_duration_ms": provider,
    }
