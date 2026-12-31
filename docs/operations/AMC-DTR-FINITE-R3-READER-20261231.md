# Finite DTR R3 — optional read-side owner projection

Source-only candidate, not deployed. Existing V5 inputs and metadata
worker remain unchanged. The optional private config key
`dtr_finite_policy_sha256` binds mode-0600
`owner-amc-dtr-finite-policy.json` in the existing private data root.
Its exact schema is `company.mc.dtr-finite-reader-policy/1`, with
`stage_root` and `r3_root` supplied by the owner-bound deployment
plan; never store actual paths in Git. Without this option the
existing output is unchanged.

The reader binds the exact R2 stage manifest, original native
activation, owner admission, source manifest, queue plan, policy,
home/queue inode identities, predecessor archive and R3 activation
receipt. Current finite receipts are read under one bounded no-follow,
same-owner private snapshot, with end-of-read inode checks. The three
actual accepted journal terminals through 11:01 MSK are exact anchors;
subsequent journal entries must have canonical identities, increasing
time, bounded scope and quota, no started-cell loss or verified-cell
replacement, and current latest bytes must match the final journal.
The producer's `predecessor_latest_sha256` is deliberately a fixed
historical predecessor, not a hash link between consecutive finite
ticks. Immutability relies on the admitted cooperating owner-only
producer; this is not a signature against the machine owner.

Only currently demonstrated normal VERIFIED/PENDING/MISSING receipts
are promoted. Compare exact started cell roster, sealed listing and
member intent/transfer/result/commit SHA bindings, ledger and actual
receipt-derived totals; confirm blob presence and identity, not a new
archive content rehash. Review/retry/expired/invalid/unsupported
receipts, race, scope drift or malformed report cause a dated anchor
fallback, not a current claim. No filesystem writes or lock creation;
no subprocess, network or registry access. 32 MiB total per view
cap; no silent truncation. The 11:01 independently admitted anchor is
a conservative fallback, not a persistent cache of every later view.

The 16-cell denominator is independent of the report's wider
historical corpus. Use the existing exact report/shortlist validator,
deduplication and price/URL checks. A fresh terminal and attempt
receipt within 45 minutes may show a recent archive observation;
after cutoff, HOLD/STOP or stale/failed attempt show dated only.
No output claims live status, legal eligibility, or full market.
Candidate table is primary for the admitted group, old V5 historical
table available in a collapsed detail. Sionika is unchanged.

Read-only source check against real native receipts on 31 December:
3/16 VERIFIED, 2 PENDING, 11 MISSING, 1,308 XML; three historical
shortlist rows, no new actionable bid established. This is not live
portal acceptance. Synthetic tests validate malformed scopes/counters,
private file custody/symlinks/hardlinks, member binding/blob presence,
unavailability, stale/legacy view, and existing owner rendering.
Separate independent source review plus exact operational config,
rollout/rollback stage and live owner GET inspection are required.

F01 correction: validate the producer's civil `closed_through` from
the intent tick (earlier of UTC/MSK calendar date minus one day).
The civil closure advances at UTC midnight January 1, while the
admitted cell scope remains December 29–30 and cutoff January 2 UTC.
Cross-midnight fixtures include the MSK-only midnight, UTC midnight,
forged civil dates, unchanged denominator, and cutoff rejection.

F02/F03: exact attempt receipt schema/field set, timestamp at or after
the last terminal publication and matching successful terminal status
are required for a fresh observation; a valid later failed or mismatched
attempt is dated-only. The finite block owns its observation status;
the legacy archive's generic attempt warning remains in its collapsed
historical detail and is not repeated against verified finite evidence.

## Actual V6 acceptance — 31 December 2026, 12:13:01 MSK

This dated outcome supersedes the initial source-only deployment status above:
the exact owner-only production V6 overlay was installed and independently
accepted (actual PASS), source commit
`82cd2ba83ec7c1b40d6b0230e5347980b23c7f82`, tree
`5e24c9d17e638119d7ef874777f217e079044324`.
Independent actual receipt SHA-256:
`1e54088638a26e1b65e5987c5af80c0193c7f7bd5b93684e2f1b82887fd40952`.
Live portal registration plist SHA-256:
`309d52a22f8ba2262f724d2500f1ff1c8b35443a7f6f0835848d04752922c068`.

Owner GET: five 200, expected validation 400, unauthorized direct GET 403.
The live finite block rendered OBSERVED: 3/16 verified, 2 pending, 11
missing, 1,308 XML. Sionika unchanged; previous V5 archive remains in
collapsed historical details. No whole-market completeness, current
eligibility, new database write, collection or AWM activation is claimed.
The finite owner-only read-side is now operational; future natural
receipts update it within the admitted scope, otherwise dated fallback.
Do not extend the finite collection window or promote overall roadmap
closure on this receipt alone.

## Actual V7 owner interface acceptance — 31 December 2026, 15:46:42 MSK

Exact, owner-approved portal-only rollout completed with exit 0; independent
actual read-only review returned GO. Activation receipt SHA-256:
`9be19b86062cd82c5b154313e6a5e2cd9c9c169ae4a3f0e99a92b5906acbd95e`.
The staged manifest SHA-256 is
`6484ed53bf7741055a195257e8a16a94fc3c94000ecb6008eee8eab220e332fe`;
installer SHA-256
`9a011e1a0ff16da4d674e0c00ace7fb8069eb356247b1358ff92379bec6011a4`.

The two independently accepted source components are exactly:

- DTR owner summary and collapsed diagnostics: commit
  `6442599b7c939e75d42ef356a9d69f7314f5f153`, tree
  `ff92a02e918f7c3debd1fcfd379ad9074e648f81`.
- Owner project source index and navigation: commit
  `132a4be87d8bafa4dbd73de941bff113f469c001`, tree
  `e080a41b3cf7d7477005f142e2a4c4ec9aed7140`.

Native registration changed portal PID 4686 → 25503. Current portal plist
SHA-256 `a1f6fb65cc62085cab745e627a08b5eaa5cf6b7921136a9ebc98b4529f62aeb7`.
The previous V6 plist `309d52a22f8ba2262f724d2500f1ff1c8b35443a7f6f0835848d04752922c068`
is retained byte-exact for rollback; metadata registration and source pins
were unchanged. Independent actual owner GET: five 200 (home, registry,
analysis index, known analysis card, approvals); invalid batch 400,
unauthorized direct 403. All 23 project anchors and targets were verified;
project sources remain evidence-labelled, not claimed completed tasks.
The DTR was honestly DATED: 3/16 verified, 2 pending, 11 missing (1,308
XML in the last dated observation); no fresh market-wide result inferred.
Sionika and AWM navigation remain visible. No database write, provider
request, metadata update, additional service or schedule change was made.

This acceptance concerns only the two source components and the portal
interface. The separately reviewed analysis-card executive summary
`e6450c04306172b89bf6e79b9466cd9fe686404e` and the canonical reconciliation
branch are source-only, not installed by V7. Formal roadmap closure and
broader registry/market completeness are not inferred from this switch.
