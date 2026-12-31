# AMC — display actual finite grouped DTR coverage (source plan, not admission)
Date 2026-12-30. Scope: read-side only; depends on the independently reviewed
exact native A1 producer schedule/receipt contract. No source request, scheduler
activation, signature, fabricated receipt or production change is authorized by
this plan.

## Practical gap

V5 already shows a genuinely verified one-cell historical R5/R2 observation
(8/8 archives, 789 XML, 775 latest distinct registries, 3 preliminary IN,
2 separately price-profile active, 772 OUT). Its exact pins are immutable
and deliberately cannot accept a future source by reading a new pointer from
the same directory. The current canonical metadata still supplies its eight
existing inputs, including the previous dated archive and independent
dual-profile DTR launch failure. Do not replace them, change the V5 proof or
simulate freshness. Existing `company_mc_dtr_shadow_pointer` correctly
only admits its earlier exact Dec27–29 matrix and old journal schema;
`company_mc_dtr_partial_attempt` correctly only admits one scoped listing
and its continuation. Do not relax either validator to accept grouped
multi-cell updates.

## Correct operator projection

A1's finite R2 staged plan is Dec29+Dec30 UTC, regions 77 and 78, 44-FZ
EF/EZK/EOK and 223-FZ purchaseNotice: 16 distinct cells. Original R5/R2
verified one Dec29 cell; seven other Dec29 cells require actual observation.
Eight Dec30 cells are not eligible before closing the source UTC day
(Dec31 00:00 UTC = 03:00 MSK). Exact staged plan and authority are currently
not approved or activated; do not create a synthetic future source receipt.
A finite plan does not mean complete current market coverage.

Display one concise block, separate from the old source archive and old
DTR run-status:

* Before another verified terminal: “Поиск по архивам: 1 из 16 ячеек;
  1 из 8 доступных сейчас. Следующие 8 — после 03:00 МСК. Проверено 789
  документов; текущий рынок не подтверждён.” Show the actual historical
  observation clock. Plan/scheduled state is only displayed after its
  exact schedule is genuinely admitted and observable; do not infer that
  a scheduler has started from a plan file.
* After a real terminal group: completed/total plan, completed/due,
  pending/review/missing counts and next allowed group time separately.
  “Закрыто 5/16 ячеек (5/8 доступных), 3 требуют проверки” is a UI
  example only, never source facts. A verified empty listing is explicitly
  distinct from missing/pending; only complete exact source receipt
  with no archives and no rejects proves empty one cell.
* Candidate count is optional: use independently validated scoped listing,
  verified archive receipts and deduplicated latest revision screen from
  all admitted cells. Display “2 кандидата в проверенной части; актуальность
  и допуск не подтверждены” only when precisely that screened subset
  is actually bound to the source proof. Do not add counts across archives
  because a later revision can replace an earlier identity. Keep
  preliminary IN/OUT, price ceilings, reject details and source hashes in
  collapsed diagnostics. Never display “закупок нет” solely from zero in
  incomplete scope or source error.
* A source error or a withheld review never advances verified counts.
  If new proof is absent/corrupt/future, show last admitted dated observation
  and “текущий поиск не подтверждён”. Staleness is not absence of tenders.

## Trusted automatic path, proposed

Prefer one independently admitted read-only portal reader, analogous to V5,
using actual fixed finite producer control root, schedule admission and
terminal/journal contract; retain current native metadata worker unchanged.
No extra persistent database, source collection by portal, model analysis
or approval operation. Existing V4 batch/registry/analysis and owner-bound
GET authorization remain intact; new reader may only render the source.
A1 R2 stage specifies `home/latest.json`
(schema `tender.dtr-soap-owner-latest/1`), immutable per-tick
`home/journal/tick-*/intent.json`, `result.json` and exactly bound
`home/reports/report-tick-*` files REPORT.json, screened.jsonl,
active-shortlist.jsonl. Group result has `finite_group_ledger` compact
started-cell immutable roster SHA, `finite_group_admission_sha256`,
`finite_group_source_manifest_sha256`, scope/coverage/caps/status.
Per-cell listing/commit/member receipts live at fixed queue-store cell root;
A1's exact seeded R2 terminal preserves the already verified cell.
Source `journal_complete` and `prior_ledger` validate report/shortlist and
detected drift. These are staging facts, not actual result or owner authority.
Build the exact decoder only after the final admitted producer schema and
actual first terminal are available.

1. Independently review the exact finite producer package/manifest, fixed
   schedule scope/date closure, allowed group roster, command, limits,
   output namespace, and actual owner authorization/scheduling. Bind these
   immutable pins in the new reader's own source admission; do not use
   a self-reported dynamic digest as authority.
2. Authenticate the actual source control file custody and producer
   admission, owner-only canonical absolute root and fixed file names.
   Use existing strict JSON duplicate/nonfinite rejection and stable
   no-follow owner/private inode/size/mode reads. No URL/path from a receipt
   is opened without exact approved root/relative roster validation.
3. Validate each actual journal intent/claim/terminal and predecessor chain
   against admitted finite plan, exact command authority and group order;
   require monotonic closure/observation times, no skipped/duplicate or
   out-of-scope cells, no unproved replacement of earlier verified cell.
   A dynamic result can be accepted automatically only under this
   pre-admitted trusted producer contract, not a new owner grant per read.
   Preserve historical R5/R2 seed separately by exact pins. A newer source
   attempt should not reclassify a verified seed without separately
   supported explicit source correction semantics.
4. Validate native source actual per-cell listing scope, deduped distinct
   archive roster, verification/reject/pending/review counts, relation to
   terminal and report/shortlist/receipt chain; require all expected cells
   represented (or fill only explicitly authorized NOT_DUE/MISSING states
   from exact plan, never omitted denominator). Actual cumulative counts
   computed from unique authenticated cell identities, not user/model
   number or aggregate global historical report. For a 16-cell terminal
   with 16 verified cells, say “16/16 в выбранном архивном охвате”, not
   market complete/current source eligibility.
5. Read actual candidate shortlist only if producer/final report binds
   exact screened rows and stock revision/identity/price-policy proof.
   Existing `read_active_export` is narrow source parser; returns explicit
   null completeness and protects links. New candidate rows remain separate
   from owner business registry and AWM handoffs. Do not silently substitute
   a new archive into current old DTR metadata. A broader approved
   publication path can follow later, independently. Partial/review state
   cannot be promoted based only on a global historical screen.
6. Display fresh result automatically on each owner home GET within actual
   observation window. New terminal must supersede earlier dated display
   only through exact chain validation. If finite source missing/inconsistent,
   retain V5 historical observation and explicit unavailable/current
   incomplete. Immutable planned authority is not a guarantee of natural
   launch or current result. If a shared long-running consumer later needs
   history, use existing canonical metadata writer under its admitted lock,
   no side database. This is not required for minimal portal-only update.
7. New exact portal release only after independent source and exact native
   package review/owner admission; preflight actual CP315 native path and
   owner read-only data, then one portal plist swap. Current metadata
   worker/aggregate/DB/scheduler/receipts untouched. Prior portal definition
   and package rollback only, no replay. Confirm actual GET
   root/registry/analysis/card/approval/batch-invalid/direct policies,
   old archive and Sionika parity, no native business writes.

## Tests before admission

Exact actual seed + first later native terminal observed (not invented),
no-result/NOT_DUE/complete-empty/partial/review/cutoff/schedule stop fixtures;
incorrect clock/source admission/plan manifest/owner identity,
future/foreign region/law, duplicate/missing matrix cells, altered
intent/claim/receipt chain/report row, replay/older result, symlink/hard
link, mutable file race, invalid JSON and source count mismatch; stale
result remains dated. Test no network/DB/provider calls and no write by
reader, exact old UI absent source, only added human-facing group progress,
old archive and Sionika separate. Mock future 16/16 demonstrates still
scoped only; actual owner portal natural readback needed for operational
acceptance. Keep exact candidate, required authority and release statuses
separate. No tests count as actual ongoing scheduler operation.
