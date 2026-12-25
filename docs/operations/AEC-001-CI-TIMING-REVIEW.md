# AEC-001: review of supplied CI timing metadata

This data-only slice of draft PR #47 consumes caller-supplied run attempt,
job list and optional provider timing metadata. It does not fetch, request,
cancel or rerun workflows, read credentials, persist records or change CI.

Provider-reported run duration is distinct from the observed job interval
span and the sum of individual job seconds. Peak overlap counts half-open
timed job intervals, not the total job count or observed resource consumption.
Job sums, spans and overlap require a completed run, an explicit matching job
list total and all job endpoints. Incomplete or unsupported timing is null,
not zero; the original 24-hour per-job and 100-job scope is retained.

Every summary metric includes the number of completed attempts with a known
measurement. Unknown conclusions and nonterminal attempts are separate from
known non-success conclusions. A provider billable-ms value is metadata only,
not invoice cost, labor, savings or a workflow policy decision. Inputs remain
unmodified. No provider receipt authentication is claimed.

`python3 -m unittest discover -s tests -p test_company_ci_timing_review.py -v`

AEC-001-084/086/089 remain open where operational, economic and acceptance
evidence is required.
