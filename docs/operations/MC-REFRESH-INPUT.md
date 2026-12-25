# AMC current refresh input (offline)

```sh
node tools/company_mc_refresh_input.mjs PRIOR-INVENTORY.json PRIMARY-REFRESH.json SUPPLEMENTAL-REFRESH.json
node tools/company_mc_refresh_input.mjs PRIOR-INVENTORY.json PRIMARY-REFRESH.json SUPPLEMENTAL-REFRESH.json BASE-REPORT.json
```

Three explicit regular JSON inputs produce the optional `current_refresh` object on stdout. With a fourth report input, the command replaces only its `current_refresh`, leaves the historical projection, supplement, dates and owner preference intact, and invokes the existing offline report renderer to emit complete HTML on stdout. It emits nothing on an invalid input. No file writes, network, discovery or authorization.

Only previously scoped byte-identical boards are supported; exact source metadata and unchanged marker counts must agree. A changed or unavailable board requires a new source observation/inventory. Digests bind supplied bytes, not authenticity or acceptance.

Unrefreshed and isolated sources remain unknown; primary and supplemental observations remain separate from the historical snapshot. Not live monitoring or task acceptance.

`node --test tests/test_company_mc_refresh_input.mjs`
