# AEC-001: offline projection of CI timing

Source-only candidate for Company base
cf2a8f7ce3d099961113139ece3885738cc2e6ac. Motivated by draft PR #47 head
387b68694e875457eef94225b9bc357ae361aafd. The draft reports the number of
jobs as maximum parallelism, which overcounts sequential jobs. This candidate
does not import the draft collector, workflows, repository list or timing API.

Use tools/aec001_ci_timing_projection.py project_attempt(attempt) with a single
explicit complete run-attempt record: positive integer run_id and run_attempt,
status "completed", total_count matching 1–100 jobs, and optionally a
provider-observed run_duration_ms (integer, not a billing record). Each completed
job supplies positive id, matching run_id/run_attempt, and started_at/completed_at
as UTC timestamps with Z and at most three fractional digits. Input is already
normalized; this module does not establish provenance or check an API response.

The report keeps job count, peak simultaneous job count, sum of job durations,
observed job window span, and provider-reported run duration separate. It treats
job windows as [start, completion); zero-length jobs do not contribute to peak,
and missing provider duration remains null. Invalid, mixed, and partial lists
fail with ValueError. There are no source reads, file writes, or live calls.

Test from the repository root:
python3 -B -m unittest discover -s tests -p test_aec001_ci_timing_projection.py

No savings, invoice cost, measured parallelism on a real run, or deployment
result is asserted. No workflow, pipeline or report is switched by this candidate.
