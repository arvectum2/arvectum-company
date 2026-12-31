# AMC owner procurement sibling sections

The AMC home owns a distinct automatic DTR table: title, buyer, NMC, deadline,
law, official link, and filter result. An incomplete/unrestored actionable
source has an explicit unknown row, never a fake listing or zero market.
Verified DTR read-only run status and bounded SOAP observations are secondary
collapsed diagnostics. Manual public-copy candidates are separate dated
controls, not DTR results or verified eligibility/official status. Official
EIS URLs and public-copy URLs must match finite verified-origin shapes.

SIBUR is a separate table from a bounded typed first-party registry shortlist.
Its scope/clock/cardinality and exact canonical registry-page URLs are validated;
stale/unavailable results have no actionable links. Published organizers are
labeled organizers, not proven buyer. Unknown price remains unknown. Neither
SIBUR coverage nor shortlist proves open whole-market or GEH coverage.

This pure renderer does not access the network or database, trigger any
collector, or submit anything. The parent private AMC owner endpoint and
source refresh publisher are separate deployment actions. No change to AWM.

## TA-AMC-END-TO-END-01 · Owner workflow and scoped daily preview

The existing AMC home keeps discovery on `/#arvectum-tenders` and renders a
visible archive timestamp, age over 24h, archive-plan region codes and verified
slice denominators per law. Where a valid observation exists, the displayed
attempt is dated separately from the archive. A successful attempt never
implies a fresh or complete market; incomplete and unavailable views are
not green. Scope comes from the existing validated export, not a hard-coded
geography claim. Sionika input and rendering are unchanged.

The same home page contains a read-only, collapsed preview for the current
source slice: today's published candidates in the slice, rows needing data
review and at most three upcoming source deadlines. Expired rows do not
appear, and unknown deadlines are not counted as dates. No validated slice
means unknown, not zero. This preview is not delivery, an independent market
query, a recommendation, an auction date, or a confirmed legal status.

The same owner registry accepts a read-only `stage` query and retains its
search, sorting, archive filter, forms and authorization. Stages are disjoint:
archived; reported winner (with canonical linked, non-archived signed
contract if actually present); recorded loss/other result; actual recorded
submission pending outcome; owner GO without submission; undecided, deferred,
and NO-GO. Native results or linked contracts are not inferred from a
historical owner annotation or AI recommendation. Conflicting notes show a
reconciliation prompt without changing values. Discovery, analysis and the
operator's next step are linked from the existing interface; analysis data
are not fetched per registry row.

Boundaries: AC15 source presentation and AC16 preview only. A1 owns
verified wider DTR coverage and operational freshness, A2/A3 own evidence
availability/analysis, A4 owns reconciliation/auction lifecycle and typed skips.
Production admission/refresh, a durable authorized digest channel, 72-hour
observation and independent acceptance are not established by these tests.

Verification (fixture only, does not read production or send anything):

```sh
python3.15 -B -m unittest discover -s tests -p 'test_company_mc*.py'
TEST_OUTPUT=/absolute/private/scratch PYTHON=/opt/homebrew/bin/python3.15 node tests/amc-tender-operator-browser.mjs
```

The optional browser test uses the existing owner GET handler on an ephemeral
loopback port with synthetic data and identity. It checks 320, 393 and 1280 px,
stage navigation and filtering, no horizontal overflow, scoped coverage and
collapsed details; two synthetic 393 px screenshots are written to scratch.

### Separate read-side daily contract (AC16, not activated)

A deterministic `tools.company_mc_tender_daily_digest.daily_digest` now accepts
the existing admitted DTR archive/shadow envelopes and, optionally, the existing
organization-bound `RegistrySnapshot` from the owner service (not partial
pages or scraped HTML). The trusted caller must already have authorized scope;
the function itself neither authenticates nor reads a database. The contract
rejects other organization IDs, duplicate registry identities, future clocks
and synthetic registry snapshots. Test fixtures exercise the exact
actual-shaped contract without touching production.

Output `company.mc.tender-daily-preview/1` has a stable Moscow-day
`daily_slot_id`, changing evidence `revision_sha256`, scoped archive status,
per-law slice coverage, bounded upcoming deadlines and canonical lifecycle
counts. Only active records with a true submitted flag and a pending recorded
outcome count as awaiting results. Owner recommendations, verified analytical
results, auction dates and new official results remain unknown until A1/A3/A4
publish approved data contracts; none is inferred. The human-readable preview
is not a sent notification. No new queue persistence or sender is installed;
the stable daily key is supplied for the existing sanctioned delivery
consumer's deduplication, not proof of its implementation.

Read-only deployment audit: the scheduled DTR job is distinct from Sionika's
commercial-watch and the local Company AMC report pilot. Tender Agent source
has its existing manager digest `GET /mobile/v1/digest/latest` and a gated
native APNs event dispatcher. That existing mobile digest selects a latest
single DTR run; it is not whole-market coverage. No actual active, owner-
sanctioned corporate daily delivery route or successful delivery receipt was
established by this audit. Native DTR source may dispatch its own event types;
do not add a duplicate event sender or subscribe/register a new recipient.
Actual sender configuration, device/channel approval, deduplication and
receipt verification remain separate prerequisites. No settings or key access,
sender calls, credential inspection, subscription, live mutation or schedule
change were performed.

Replay:
```sh
python3.15 -B -m unittest discover -s tests -p 'test_company_mc_tender_daily_digest.py'
```

### DTR readback consumer rebind

The producer's separately staged read-only smoke acquired the same typed
`tender.dtr-owner-readback/1` envelope for the active native backend
`41d24ddf0be6b1636243b013193eb7e5ed05d270`, with the unchanged reader digest
`50b7fc8205ec01478b37cc55d664b47ad3d8a897d4c8372ffd92c23213ae6da9`.
The consumer binds only the new release; prior-release and wrong-reader
receipts are rejected. The actual staged receipt replay read both profile
runs with errors and rendered both as incomplete. No automatic market
card or completeness claim is inferred from backend status. This patch
requires the coordinated producer/consumer rollout and independent
acceptance; neither live service nor status input was replaced.


## Owner direction 31.12.2026 — common procurement search, separate private participation

[AMC-003 Spec Kit](../../specs/003-amc-procurement-search-ux/spec.md) extends the existing owner view with one authorized corpus search and the existing “Мои закупки” registry. It reuses TA-013/014/015/016 and DP consumer contracts, not another collector or database. Saved Arvectum/Sionika and personal filters are views over the admitted corpus, not acquisition limits; private commercial/owner data and all facets/search/cache/export remain scoped by ACL. Current V7 evidence and source/coverage constraints remain authoritative. This is a design for a distinct missing UI slice, not an operational market-search claim or permission to update production.
