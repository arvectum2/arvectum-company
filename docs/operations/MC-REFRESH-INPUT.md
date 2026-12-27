# AMC current refresh input (offline)

```sh
node tools/company_mc_refresh_input.mjs PRIOR-INVENTORY.json PRIMARY-REFRESH.json SUPPLEMENTAL-REFRESH.json
node tools/company_mc_refresh_input.mjs PRIOR-INVENTORY.json PRIMARY-REFRESH.json SUPPLEMENTAL-REFRESH.json BASE-REPORT.json
node tools/company_mc_refresh_input.mjs PRIOR-INVENTORY.json PRIMARY-REFRESH.json SUPPLEMENTAL-REFRESH.json BASE-REPORT.json REFRESH-AGE.json
```

Three explicit regular JSON inputs produce the optional `current_refresh` object on stdout. With a fourth report input, the command replaces only its `current_refresh`, leaves the historical projection, supplement, dates and owner preference intact, and invokes the existing offline report renderer to emit complete HTML on stdout. It emits nothing on an invalid input. No file writes, network, discovery or authorization.

With the optional explicit fifth file, pass the assessment object supported by
the offline renderer, for example
`{"assessed_at":"2026-01-02T11:00:00.000Z","max_age_seconds":3600}`.
This replaces only `current_refresh_age` in the in-memory report, including
any inherited assessment of an older snapshot; base bytes are unchanged.
Use the exact assessment time for this snapshot. The renderer validates
it against the refreshed source receipts; a missing, malformed or premature
fifth-file value fails closed without HTML, never falling back to an earlier
assessment. Four files retain any assessment from the base report and the
renderer rejects an assessment that predates the new refresh. To omit an
assessment entirely, use a base report without that optional field and four
inputs. The three- and four-file forms without an assessment are unchanged.
No clock, scheduler, scanner, inferred age threshold or new policy is used.
This five-file form depends on the offline renderer's `current_refresh_age`
support described in [MC-OFFLINE-REPORT.md](MC-OFFLINE-REPORT.md).

Only previously scoped byte-identical boards are supported; exact source metadata and unchanged marker counts must agree. A changed or unavailable board requires a new source observation/inventory. Digests bind supplied bytes, not authenticity or acceptance.

Unrefreshed and isolated sources remain unknown; primary and supplemental observations remain separate from the historical snapshot. Not live monitoring or task acceptance.

`node --test tests/test_company_mc_refresh_input.mjs`
