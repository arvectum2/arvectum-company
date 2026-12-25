# AMC source observation delta (MC-T012 / MC-T018)

This review-only helper compares two independently validated source inventory
candidates with stable baseline and legacy manifest. The regular source-index
normalizer is reused; its prior-mode validation remains unchanged.

Caller supplies exact UTC receipt timestamps and an explicit evaluation time
and age limit. The UTC receipt date must match each inventory's `as_of`.
Age is measured from the supplied receipt timestamp, never from a historical
commit date. The helper cannot authenticate those timestamps and has no
default threshold or connection to the watcher/F11 freshness rule.

Reference observations are classified as same bytes/revision, same bytes
with different revision, changed content, unknown transitions, added/absent
references or inconsistent fingerprints/pins/metadata. A differing revision
does not establish ancestry, and missing or unknown observations are never
inferred to be unchanged or accepted. No readiness or authority is inferred.

Run the synthetic tests:
`node --test tests/test_company_mc_source_observation_delta.mjs`

MC-T012 and MC-T018 remain open; no scanner, source update, receipt
authentication, runtime integration or production change is performed.
