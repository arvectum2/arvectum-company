# Offline Mission Control report

This standalone, read-only renderer displays a **partial source snapshot**, not
the live owner queue, accepted work, current repository state or permission to
execute. It does not scan repositories, read service credentials, call a
network endpoint, write files, or alter an admitted Company/OS source.

## Use

```sh
node tools/company_mc_offline_report.mjs INPUT.json > project-report.html
```

The single explicit file is read as UTF-8 JSON. The CLI renders in memory and
writes only HTML to stdout after validation; the caller chooses the output
destination (the redirection is not performed by the tool). Exit 2 means wrong
arguments; exit 1 means unreadable, malformed or incompatible input, with no
partial HTML; exit 0 means rendered. Open the generated HTML in a browser; it
includes in-page search and filters and uses no external assets. The filters
separately select local open-marker count (positive, explicit zero, unknown)
and primary remote refresh observation (observed, unknown, not supplied).
An explicit zero is scoped to read boards; none of the filters constitutes
a ready/blocked work queue or replaces evidence/acceptance checks. Filtering
changes only card visibility, never data or aggregate counts.

## Input

The JSON object consists of:

- `as_of`, `supplement_as_of`: source observation dates, YYYY-MM-DD; not the
  application execution time.
- `base_brief_sha256`: the SHA-256 of the sealed input brief candidate.
- `projection`: already validated output of
  `tools/company_mc_brief_projection.py::project_brief_counts`, with
  `coverage="partial"`, `actual_acceptance_verified=false`,
  `complete_company_coverage=false`, project `cards` (ID, label, local
  coverage, source-commit pin, counts and evidence qualifications) and the
  corresponding `summary`. This is the projection of the
  `arvectum.company.mission-control.project-brief-candidate/2` source, not
  the source candidate itself.
- `supplement`: the separate bound supplement object,
  `schema="company.mc.source-supplements/1"`, `base_brief_sha256` matching the
  base, `remote_report_sha256`, unchanged `local_summary`, and
  `projection` from `project_source_supplements` (both public remote main
  observations and isolated noncanonical observations remain separate, with
  per-scope counts, project identities and source pins).
- optional `owner_priority_project`: one exact existing project label to
  show first with the P0 marker; explicit owner preference only, not a
  measured progress indicator. If omitted or null, no priority is assigned.

- optional `current_refresh`: the bound `company.mc.current-refresh/1` object
  from the separate accepted observation of prior exact task-board paths on
  public remote main. If present, also provide `base_inventory_sha256` from
  the original sealed brief candidate's task-inventory binding; it must match
  `current_refresh.base_inventory_sha256`. It carries the observation date
  and UTC time, the two refresh report hashes, primary rows with prior/current
  commit, known partial board counts, and explicit null unrefreshed rows for
  every other project; separately, supplemental remote rows with observed
  revision and known board/open counts (other counts remain null). The
  isolated noncanonical source is not refreshed. Prior pins, per-project
  and aggregate counts, labels, identifiers and observation times must
  agree with the reports and earlier projections. No new paths are scanned
  or coverage inferred; no current number is assigned to an unrefreshed row.
  Each card shows the historical counts and separate refresh observation;
  absence of this optional object leaves the original offline view intact.

- optional `current_refresh_age`: use only with `current_refresh`; provide
  `{"assessed_at":"2026-01-02T11:00:00.000Z","max_age_seconds":3600}`
  (example, not a fixed policy). The explicit UTC millisecond timestamp may
  not precede the refresh snapshot. The age limit is a nonnegative whole
  number of seconds with safe millisecond conversion. Each observation is
  evaluated against its own supplied timestamp: at the limit is within
  threshold, over the limit is stale, and no receipt stays unknown.
  The main and previously observed supplemental public scopes are tallied
  separately. This does not authenticate timestamps, change marker counts,
  affect filters, apply the Source Watch 30-hour threshold, or evaluate
  task status or acceptance. With no assessment, existing output is
  unchanged. The renderer does not read the clock.

- optional `local_board_review`: `schema="company.mc.local-board-review-input/1"`,
  matching `base_brief_sha256` and `base_inventory_sha256`, SHA-256
  `receipt_report_sha256` of the supplied local-reader result, the explicit
  earlier `prior_boards` manifest accepted by the receipt adapter, and
  `report` equal to the output of
  `python3 -m tools.company_mc_local_board_read INPUT.json`. This adds
  a separate local-observation section for each project/scope, including
  changed source text and marker counts for exactly supplied paths. The
  prior manifest may cover fewer paths than the earlier snapshot; any
  omitted or unreadable board stays unknown, not zero. A partial supplied
  scope has null totals. The earlier source pin, project/scope membership,
  prior fingerprint, receipt status, known/unknown marker counts and
  aggregate counts must match. The renderer does not authenticate the
  supplied manifest or receipt-report hash; the caller provides them from
  the previously reviewed source and exact local result. No local paths,
  raw board text, remote-main freshness or completion claims are emitted.

- optional `source_watch_summary`: sanitized aggregate from the **existing**
  Company Source Watch display report only. Schema
  `company.mc.existing-source-watch-summary/1`, source_schema
  `arvectum.company.project-source-watch-report/1`, scanned_at (explicit UTC
  timestamp) and assessed_at (explicit UTC timestamp or null), report_sha256,
  source_sha256, source_blob, source_as_of (the approved 2026-11-20 baseline)
  and coverage: projects=22, source_refs=35, os_exact_paths_delegated=5,
  review_signals with all five explicit contract signal names
  (changed_source_review_required, observed_source_unchanged,
  unscoped_repo_activity_review, incomplete_source_evidence,
  existing_os_collector_review_required). Values are integer counts or null;
  known counts may not exceed 22, and all-known counts must sum to 22.
  The explicit automatic_approval, automatic_source_repin,
  canonical_status_modified, organizational_authority_provided,
  execution_authorized, business_stage_updated and actual_acceptance_verified
  flags must be false. This summary is distinct from the task-board scope;
  no project detail, local path, raw report or operational status is accepted.
  Age is computed only between supplied timestamps, preserving up to six
  fractional-second digits in ordering and the exact 30-hour threshold;
  the displayed hours are rounded. A 30-hour age threshold
  is not health, delivery, freshness of individual repositories or acceptance.
  The approved baseline hash/blob are checked against the Company contract,
  but the offline renderer does not authenticate the supplied report hash or
  authorize the live F11 reader. No report access, new schedule or collector.

Project identity membership and summary binding are checked when rendering.
Each supplemental scope aggregate displays the number of projects with known
values for every metric, against the number of observed projects in that scope.
Known explicit zero counts toward coverage; null does not. The renderer
reconciles each aggregate sum and known-observation count with its supplied
project rows and rejects incompatible coverage or duplicate project/scope rows.
Use the existing source-inventory/brief/supplement projectors rather than
inventing an additional scanner or filling missing counts. Null is
unknown, zero is an explicit observation. Counts from different source scopes
are not added to the local denominator. The renderer does not authenticate
hashes or independently establish canonical status, freshness or acceptance;
those must be assessed separately. The source code contains no project
snapshot data.

```sh
node --test tests/test_company_mc_offline_report.mjs
```

Tests use fictitious data only; no network or actual private inputs.
