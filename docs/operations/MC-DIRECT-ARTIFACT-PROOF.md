# Explicit AMC direct artifact proof for AWM (source-only)

The accepted AMC completion selector
`tools/company_mc_pilot_completion.py` projects already verified completion
metadata. It intentionally does not read files, verify custody, expose artifact
sizes/hashes, or produce the AWM direct artifact proof. This module adds only
the narrow producer projection for the already-approved AWM contract
`awm.amc-validated-direct-artifacts/1`.

Call `project_direct_artifact_proof(receipt, verified_artifacts,
expected_input_sha256=..., as_of=...)` from an already authorized owner-private
consumer. No filesystem, network, clock, scanner, CLI, scheduler, service
change or actual output contents are included.

- `receipt`: original parsed `company.mc.pilot-run-receipt/1` terminal receipt
  mapping from the same run. The trusted source caller must independently
  establish that this is the published terminal receipt, verify its exact byte
  digest and actual same-run regular owner-only output artifacts.
- `verified_artifacts`: independently held observations, with exact fields
  `schema=company.mc.verified-pilot-artifacts/1`, `origin=direct`,
  `run_name`, `receipt_sha256`, and `outputs` with only
  `report-input.json` and `report.html`, each `{sha256,bytes}`.
  These are **not** self-asserted claims made by copying the receipt's declared
  output pins. The already authorized caller independently verifies actual
  output bytes and sizes, same-run origin/custody, and direct invocation
  origin (the runner's receipt alone does not establish direct vs scheduled).
- `expected_input_sha256`: independently held exact inventory/base_report/config
  pins; `as_of` explicit canonical UTC microsecond Z timestamp.

The adapter uses the exact runner's existing canonical serialization and SHA
helpers for receipt hash comparison (not another hashing contract), validates
receipt metadata with the existing R2 completion selector, and matches the
independently held artifact SHA/size observations against the receipt. If the
selector rejects freshness only because the watch is stale, the same single
run is checked at its exact preparation time so its historical artifact can be
represented, never as current data. Invalid, absent, mismatched, future or
non-direct metadata returns None; no fallback to another run.

Output is exactly the AWM direct artifact proof or None. The caller passes the
same admitted receipt and proof separately to AWM `project_amc`. No project
counts, independent watch review counts, automated launch result, freshness,
actual acceptance or execution authority are asserted here. Neither digest
matching nor this pure projection is an independent filesystem custody check.
No new fixed file location or producer registration is introduced.

Exact source pins: AMC runner `314535733f8f2cf4fbd470c73a304a3abfcdfd26`,
accepted AMC R2 completion selector `63f40abe7b96874ff6ba04ac3991d76279bdb776`,
separately admitted AWM receipt-only adapter (exact pin held in owner-controlled evidence).
The latter is a separately released consumer, not an AMC dependency.

Tests:

    python3 -B -m unittest discover -s tests -p 'test_company_mc_direct_artifact_proof.py'

Synthetic fixture tests exercise exact proof shape, malformed metadata,
role separation, canonical receipt hash, held input/output pins, stale versus
future, and absence of I/O. In-memory integration reused the exact runner
canonical helper functions and accepted R2 selector and verified the exact
AWM R3 projection at preparation and later historical dates. No actual
receipt/report contents were read, no runtime command was executed.
