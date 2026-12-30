# Separate scoped archive progress in AMC (source candidate, dormant)

R5 one-listing observation on 30.12.2026: Moscow cell for 29 Dec, 44-FZ EF type, 8 listed distinct archives, 2 verified and 6 pending, 200 documents; of 8 planned cells, one PENDING and seven MISSING, zero complete. Current source R5 terminal is a different narrower authority/plan from the older admitted shadow pointer, so the latter correctly rejects it. The exact R5 archive report parses with one unchanged historical shortlist row and incomplete profile counts (44-FZ 10/16, 223-FZ 4/6), not an empty/current-market result. Do not publish the report as a replacement or upgrade the old archive clock. A separately admitted per-cell screening artifact is required to report the 199 latest distinct notices and no IN within the processed subset; the global report counts mix historical cells and do not prove those scoped numbers.

## Supported source contract

`company_mc_dtr_partial_attempt` reads canonical bytes with an independently verified exact external receipt pin (`tender.dtr-soap-scoped-archive-progress/1`), produces deterministic typed metadata `company.mc.dtr-scoped-archive-progress/1`, and has no signer, live provider, database or discovery. The receipt must bind original terminal/report/shortlist, listing, archive chain, authority, prior admitted archive hashes and exact scope; scope plan matrix is complete (four document families × both 77/78 regions, one or two contiguous dates). No incomplete cell can masquerade as VERIFIED. Archives, cells, XML and latest unique notices are independent counts; scope/source flags are false for market completeness, live legal status, eligibility/cancellation and scheduler activation. Screening is optional, with an independent screen hash and exact arithmetic, not inferred from the report. New ingress requires actual observation freshness ≤30 minutes, but retained stale/unavailable dated evidence remains visible as historical, never current.

The native receipt is supplied only by a separately reviewed/owner-admitted reader using external pinned custody; a caller hashing arbitrary content is not an admission. This source change does not create such a receipt, configure a source input, publish, sign, change a scheduler or alter native authority. Real future archive-only continuation must preserve same listing/predecessor, exact prior receipts, no replay; re-screen latest revisions across all verified archives, don't add prior counts. A full 8/8 archive cell is 1/8 complete cells and still incomplete market. Same-clock conflicting receipt, older source, missing predecessor, archive/count regression, old authority/source reuse and archive substitution rejected. Existing old archive object must remain identical while adding/updating partial progress. If a later legitimate archive replacement is needed, handle it under a separate admitted transition, rather than relabel old comparison evidence.

## Dormant optional wiring and rollback

Optional `dtr_partial_attempt` typed slot in existing metadata allowlist/atomic writer and AMC renderer. With input absent, prior HTML is identical. Old `dtr_active_export`, `dtr_shadow_status`, `dtr_receipt` stay separate and untouched; new visible progress is not an automatic shortlist, participant status, candidate count, or qualification. When input unavailable, writer retains the last exact dated progress with explicit unavailable status if old archive is unchanged; invalid/tampered/newer incompatible data cannot replace previous metadata. Unrelated Sionika and other sources remain identical. No business or tender operation is enabled.

Before future live activation: exact accepted source receipt and independent acceptance, actual owner package permission, current root V4-R1 native registration and exact metadata/source custody unchanged. Use existing 300s worker/shared lock and atomic canonical writer; no provider/source execution in UI. Source-only tests are synthetic and real R5 in-memory readback may exercise counts without fabricating an admitted receipt. Preserve prior metadata/portal plists and current aggregate. On rollback, remove only optional progress slot through the approved compatible writer with same lock and latest unrelated sources preserved before restoring old portal (old allowlist rejects unknown keys). Never overwrite a newer aggregate with a stale backup. No activation while owner is reviewing pending native approvals.

### Continuation with an earlier terminal not published live

Only an independently authorized trusted reader may pass the two exact admitted
pins to `parse_admitted_progress_chain`. The final independently admitted
receipt binds the original canonical receipt hash. Both are validated and the
historical predecessor is carried in the projected envelope, rather than
pretending a stale original observation was newly observed. If the final
observation itself is older than 30 minutes, the only supported first-ingress
chain state is `RETAINED_UNAVAILABLE`, with its actual date visible in the
operator panel. Both the initial and continuation receipts describe exactly one
listing cell; all other closed-day cells remain MISSING and future-day cells
NOT_DUE. Non-target states cannot change. No publication authority is created
by these pure functions or tests.
The archive-only terminal has a scoped report observation timestamp but no
global publication timestamp. A continuation may therefore carry
`source_publication_utc: null`; it must not invent a global publication time.
The original one-listing terminal still requires its exact timestamp.
A bootstrap chain binds both the original and continuation to the same
previously admitted archive report and shortlist hashes. Continuation authority
must have its own distinct exact receipt hash, never reuse original authority.
