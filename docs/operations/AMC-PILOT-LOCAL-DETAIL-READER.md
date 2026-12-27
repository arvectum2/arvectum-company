# Existing AMC pilot detail reader (source-only, no new collector)

Use the already scheduled 09:18 MSK AMC pilot output directory. The fixed
historical baseline is admitted by exact run name, independently held receipt
SHA-256 and the same three producer input hashes (inventory/base/config).
The latest selector chooses the one newest matching directory; incomplete,
malformed, symlinked, changed or stale newest candidates are rejected, never
substituted with an older result as current. Owner-only directory/file
custody, exact receipt identity and output hashes are checked; HTML is
stream-hashed, not returned or copied. The existing 30-hour pilot horizon is
preserved. Scope remains the local three projects and 41 source boards.

Use `read_pinned_pilot_run`, `select_latest_pilot_run` and
`refresh_local_projection` with the fixed admitted /1 or /2 sanitized project
projection. Both prior and latest pilot reports must have identical immutable
base ledger, prior board membership and all nonpilot source fields. Path
fingerprints, repository revision, counted group totals and actual per-board
observation times are checked; only the three local metrics may change.
Primary/supplemental records, their dates and noncanonical contexts remain
unchanged. Historical baseline can remain historical past the horizon,
latest candidate cannot be declared current when stale.

The resulting `company.mc.owner-project-local-pilot/1` envelope has fixed
baseline source pins, source receipt/report/watch SHA-256s and source times, exact historical watch
anchor and no backwards/equal-time contradictory watch receipt,
3/41 scope and no acceptance, remote-current or execution claims.
`validate_local_projection_envelope` checks this private output against the
independently pinned baseline and guards all other view layers against change.
The caller must admit the exact private runtime and publisher separately,
retain old-state watermark on an unavailable latest input, and never retime
the fallback. No live writer, new scanner, source-scope approval, route,
authorization change or production service modification is included.
