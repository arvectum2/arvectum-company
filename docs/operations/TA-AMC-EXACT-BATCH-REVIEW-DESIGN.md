# TA/AMC — one owner confirmation of an exact submission-flag batch

## Scope and present state (30 December 2026)

Owner asked to replace five separate review pages with one exact batch
review. This candidate is source-only. It introduces neither a live route,
nor an authorization adapter, native approval, automatic tool dispatch,
approval-directory access or registry mutation. The five original native
review IDs remain separate until a real, separately accepted owner UI
composition exists. Chat consent alone is not the current native approval.

Observed active AMC source:
- company_mc_owner_tender_approvals.py SHA256
  215a387e75fd3d4588b556e41d93ed577af9f13d1e821e80776009f480b8132d.
- company_mc_owner_tender_approval_ipc.py SHA256
  e1bcb8aa5f3416c8f319240254d39a322d1fbe6c2953edc0277bce6a7d92a78a.
- GET /tender-approvals?id=<one exact 64-hex ID>; POST single id, operation,
  record_sha256, expires_at, review_ticket, nonce, csrf, decision. Identity
  and Host required; POST Origin and HMAC form signature required. No global
  pending list, no batch endpoint, no execution in this handler.
- The active ARC gateway launched by existing gateway autostart was inspected
  as source only: tender-approval-review.mjs SHA256
  4b7b6b062b72d053999a989c12a70285ad13063c9e816a4a3242d9a79d594725;
  tender-review-ipc.mjs SHA256
  59cec6d5e918476c4934b733b3db40b2670a96bd2d59b456b8bdb1f183dc5ada;
  tender-service-runtime.mjs SHA256
  890c2fe89ca5e88b1e13e5a1310a44428a31faf168a68ee496dc9b6491f8ea1c.
  The two existing signed private AF_UNIX routes are /v1/tender/review
  and /v1/tender/approve, each strictly single ID. Clock and durable nonce
  are verified, actual owner actor mapped to arc-owner by private server;
  native review ticket binds actor, ID, pending record digest and expiry,
  and APPROVE rereads exact record and creates one-use permission exclusively.
  Native receipt explicitly says executed=false. The service runtime still
  requires the exact original typed tool and reverified native permission
  before a transactional mutation. No native ChatGPT batch approval API found
  in these active sources.

## Future one-page workflow (requires owner-approved source/release and IA)

1. A trusted AMC adapter receives only the explicitly named pending IDs,
   not an arbitrary pending-directory search. Produce owner-only no-store
   page with no public bearer URL and no tickets exposed in chat/URL/logs.
   Read each ID through existing signed review port; fetch corresponding
   exact current canonical owner row and show customer/title/procedure and
   card ID, revision, action, exact arguments, individual native record
   SHA, independent args SHA, expiry and earliest batch expiry. Any human
   label comes from the exact authenticated row and is bound to that
   card/revision, not inferred from a chat or price.
2. Server retains immutable manifest and exact native tickets privately.
   Browser POST carries one explicit decision and selected ordered IDs bound
   by owner-specific server-issued CSRF MAC to manifest digest, expiry,
   one-use form nonce, exact selection and origin. Verify authenticated
   owner Host/identity and same-origin POST, durable exclusive claim of
   form nonce, exact body/selection with no duplicate fields, and reject all
   if one review changes, expires, is missing or unauthorized. Subset needs
   new exact reviewed manifest. Never scrape/click the owner page or accept
   a natural-language OK as an authorization.
3. Before granting anything, re-read all original pending IDs and each
   exact owner registry revision via sanctioned read layer; compare complete
   reviewed arguments, native record digest/ticket/expiry, organization,
   per-card revision and compatible submission lifecycle. Hold if any
   unavailable, changed, stale or lotted. This preflight is not atomic:
   native write CAS still mandatory.
4. Only within the explicitly verified authenticated owner POST, execute
   the normal existing native per-ID approval path sequentially with its
   own fresh owner context/nonce and actual native ticket. This is a
   possible composition of existing per-ID protocol after acceptance,
   NOT an existing deployed batch feature. Never create approval files
   directly, reuse nonces, expose the port to MCP, expand scopes, synthesize
   grants or remove per-ID enforcement. Persist attempt state before each
   dispatch; verify signed exact native receipt with executed=false. Stop
   before subsequent dispatch at first failure, timeout, stale state or
   unknown. No all-or-nothing grant exists today: explicitly display any
   confirmed prefix and uncertain remainder, retain evidence; don't assume
   rollback/revoke or retry. For incomplete or expired batches reconcile
   actual native state and canonical history before another owner review.
5. When every native per-ID approval is confirmed and still valid, the
   original chat may separately retry each exact previously approved
   typed tool, once, respecting native one-use, same operation digest,
   idempotency key and actual current canonical revisions. Never dispatch
   changed parameters or auto-repeat uncertainty; ordinary canonical
   protected write gate must store/verify recoverable preimage under the
   transaction lock and commit the audit. Independent get/history/AMC
   readback is required to declare the record updated. Approval is not a
   registry mutation, proof of participation, or AWM handoff.

## This candidate

The pure contract in company_mc_owner_tender_batch_review.py validates a
bounded 2–8 exact distinct submission-flag operations across different
records, existing native review shape and independent canonical argument
hash, immutable owner/expiry/ticket manifest, explicit selected full set,
fresh equal review and current signed-off canonical rows. It provides
public page data (no tickets) for a future authenticated owner adapter,
and exact/partial/unknown native receipt accounting. It does not supply
HTTP/CSRF/nonce enforcement itself, mint an owner context or call the native
port. It does not make direct or broad arbitrary operations eligible. This
first narrow class permits only RECORD_SUBMITTED with empty submit payload
(no new date, price, result, decision, archival or contract fields). Existing
eligible append-only safe create/add/unknown mechanisms remain unchanged.

Synthetic tests deliberately model 5 separate exact approvals, changed
arguments/revisions/owner/tickets/selection, expiry, partial unknown and no
execution. The existing single-review/Origin security path stays intact.
Separate acceptance needed for actual page, owner authentication/CSRF nonce
durability, source of current readback, private custody, native sequential
composition (including restart/timeout/concurrent replay), signed receipts,
canonical mutation & independent ordinary-chat verification. No protected
runtime update or production approval is implied by this design.

## Page candidate (separate source delta; no live route)

company_mc_owner_tender_batch_page.py renders one exact selected set with
human-readable buyer, title, procedure, card/revision, current→proposed
submission flag, unchanged price/date/decision/result/contract, effective
expiry, and collapsible exact per-operation arguments and digests. The
independently obtained canonical row hash and human labels are pinned into
a second immutable page manifest before display, then re-read and compared
at POST preflight. The form has one explicit "Подтвердить все N точных
операций" action, no native ticket or hidden executable instructions.
There is no form submission implementation in an active handler; the
candidate PATH is reserved in this source only.

The proposed form MAC binds owner digest/actor, intended HTTPS Host,
POST/route, batch SHA, page SHA, ordered IDs, earliest expiry, server nonce
and exact APPROVE_EXACT_BATCH button. The pure validator requires single
exact Host and Origin headers, actual method/path/content type, strict
unique form keys, digest/selection/nonce/MAC matches, fresh identical
native reviews and canonical current rows. It uses same-origin Referrer-
Policy and form-action self, per A5 source correction; it does not relax
the Origin check or accept null/Referer as a fallback. Return state is
FORM_MATCHED_REQUIRES_DURABLE_NONCE_AND_NATIVE_APPROVAL, not permission.
The future real handler must authenticate actual owner from trusted ingress,
issue and retain nonce/manifest privately, claim the nonce once durably
before native composition, check current time again and preserve existing
native per-ID constraints. The candidate does not implement those live
sensitive steps.

Receipt rendering uses individually validated native receipts, distinguishes
confirmed, uncertain, stopped and not attempted, and never says a card
has been changed merely because permission exists. No automatic retry.

Candidate browser fixture loads only a synthetic local HTML file in an
isolated headless Chrome profile, no live endpoint, network, click or
native operation. At widths 320/390/768/1440 CSS px, five cards, one form,
one exact approval button, no horizontal overflow. Desktop at 1440×900:
button top 763 px, so the synthetic five-card set and one explicit action
fit on one screen; narrower displays intentionally scroll vertically.
Pure POST/markup tests cover missing/null/foreign/duplicate Origin, Host,
method/path/content type, changed form/decision/nonce, changed labels and
canonical rev, exact MAC, real HTML escaping, no native ticket exposure,
and partial receipt handling. Live authenticated browser POST, durable
nonce ledger, protected release, and actual native/DB integration remain
mandatory separate independent acceptance cases.

## Genuine optional handler candidate (next isolated source delta)

The source now has explicit optional composition
OwnerBatchApprovalService + BatchLedger, and a separate optional
tender_batch_approval_service argument in handler_for. Existing CLI/default
and protected V2 launcher are unchanged, so the new route is disabled unless
a future separately qualified launcher composes the exact existing owner
registry port, exact existing single-tender review IPC port, bound owner and
Host, and an explicit private app ledger directory (not the native approval
directory). No new gateway endpoint, transport scope or credential was added.

- GET /tender-approvals/batch?ids=<2..8 exact comma-separated IDs>:
  authenticated actual owner only, bounded strict query, no duplicate IDs,
  native REVIEW for each exact ID only, read-only canonical owner registry
  projection selected by exact card IDs, immutable page+batch, private
  durable plan record and server-issued nonce before page delivery. Native
  tickets stay private. HEAD validates shape but touches no source.
- POST /tender-approvals/batch: existing owner identity/Host gate, actual
  one Origin, no Transfer-Encoding, exact body and content type; validate
  form MAC, owner binding, source nonce/expiry and exact selected set before
  any fresh review or registry lookup. Read all exact native reviews and
  current canonical rows before claim; reject any change. Durable exclusive
  app nonce claim before first native approval. Before each native request:
  re-read exact native pending review and canonical row, compare full pins,
  check batch expiry, fsync an exact intent. Then create the established
  verified_context for that one exact owner approval inside the authenticated
  explicit POST and call only existing TenderApprovalPort.approve. Each
  context gets its own nonce and existing native ticket/record SHA. Signed
  native IPC validates per-ID gate and exclusive one-use permission.
  The return must be the exact APPROVED_ONCE_RETRY_EXACT_TOOL receipt with
  executed=false. Fsync receipt; on timeout, malformed or missing receipt,
  source change or local ledger failure stop all later dispatches.
- GET /tender-approvals/batch?status=<form nonce>: authenticated owner-only
  private receipt reconciliation, no native call, reads durable prefix,
  distinguishes confirmed one-use grant vs unknown/not attempted and expiry.
  The app claim prevents repeat of any POST even after interruption: a
  same-active-instance repeat returns status, and a new-instance CSRF secret
  rejects the old POST while status remains readable. Native approval
  receipts do not imply registry mutation. No command execution or AWM
  handoff in the batch route. The original chat must use each exact native
  one-use grant through the normal canonical tender service, then confirm
  recoverable backup/CAS/audit, independent readback and AMC.

The private app ledger requires existing canonical absolute directory mode
0700 owned by effective user, pinned directory identity, exclusive
O_NOFOLLOW files mode0600, stable inode/size read and canonical JSON,
fsync file and directory. No overwrite, no purge, no native-approval file
access. Empty/corrupt partial evidence fails closed. Process failure after
native dispatch but before receipt leaves durable intent and unknown status;
never automatically replays. Existing per-ID grants are not atomic and this
route does not claim rollback or receipt authenticity beyond the existing
authenticated port. The approved native runtime is unchanged. Future
composition must maintain private ledger storage/lifecycle, current
authoritative owner ingress, and verify exact active source version.

Candidate local tests:
- 28 Python3.15.3 unit tests across new batch route/page/contract and existing
  single approval/owner server paths; fake native port/registry only.
- Actual isolated headless Chrome HTTPS form POST through the optional
  candidate handler with ephemeral fixture certificate pinned to its exact
  SPKI, fake owner username and fake native/registry ports on loopback only:
  browser Origin exactly equals fixture HTTPS origin; one owner button
  produced five separate fake native approvals, zero registry writes,
  zero real native calls. Existing same-origin header preserved.
- Route tests prove default off, unauthorized/Host/Origin/CSRF/selection
  denied before fresh native review; HEAD no read, each native context
  distinct, replay no additional native approval, tampered current revision
  or native ticket held, stopped partial and restart/no-replay, lost
  receipt intent retained, private file modes and refused symlink/duplicate
  claims. Static page still fits one screen at desktop 1440×900.

This is not a production release, active launcher edit or live gate test.
Before activation independently accept the precise source, protected
launcher composition and genuine owner ingress/ledger storage; use separate
owner-approved exact release and verified runtime rollout. Existing
append-only create/add mechanisms and single approval page stay unchanged.

### Route F01 repair
Independent review found a narrow expiry race: durable intent fsync can
consume the remaining batch time while the individual first native ticket
is still valid. The route now samples the authoritative clock immediately
after durable intent, compares against earliest batch expiration (strict
before), mints the native context with that checked time, and performs a
final check after context creation before dispatch. At or after expiry no
native call occurs; a bound NOT_DISPATCHED_BATCH_EXPIRED marker records
exact approval ID/native record SHA/observed time. It is not an approval
or an unknown remotely dispatched operation. If marker persistence fails,
the durable intent remains unknown and the route stops; no repeat.
Independent claim/CAS/native checks remain unchanged.

Adversarial route tests delay intent fsync to exactly the earliest expiry
at operation 1, 2, and 4 (each individually still valid): zero, one, or
three confirmed approvals respectively and no additional native call.
A separate context-creation delay reaches expiry before first dispatch
and produces zero approvals. Strict marker readback rejects mismatched
record SHA, too-early timestamp and a timestamp later than observation.
Combined 33 unit tests and isolated genuine HTTPS browser positive fixture
pass. No real native calls, active changes or registry writes.

### Narrow historical WON continuation

The owner requested a second exact batch for four previously submitted,
signed historical procurements. The current lane remains submission flag
only by default. A new optional WonReviewScope in the trusted launcher
must contain precisely four independently reviewed exact request SHA-256
and complete canonical current row SHA-256 pairs, plus the exact reviewed
source/preimage packet SHA-256. Do not accept these digests from browser,
chat, query, or a generic executor. The release composition independently
pins the private scope artifact and owner-approved source packet before
instantiating WonReviewScope and passing won_scope= to the existing optional
batch service. No scope = no WON review, even if the native request exists.

This deliberately supports only a homogeneous batch of all four exact
RECORD_OUTCOME requests with outcome={"owner_outcome":"WON"}, exact reviewed
owner-chat evidence reference and same revision. No mixed operation batch,
subset, arbitrary outcome, owner decision, rank, award, date, contract edit,
archive or AWM handoff. The current canonical row must be submitted=true,
PENDING, active, owner-reported, exact pinned revision/row hashes, no lot or
handoffs, signed contract and known positive recorded offer/contract amounts;
existing award/date/ranking facts must be unknown. The four request digests
are independently matched before showing the page, and each full row hash
is checked before review, fresh POST, and per-ID native approval. The
owner-specific form, earliest expiry, one-use durable intent and native
approval mechanisms remain unchanged. The WON page shows pending→won; actual
offer/contract amounts retained, award/date/place unknown and no AWM
activation. Signed contract and owner/protocol evidence corroborate outcome;
neither matching anonymous bid price nor partial OCR is sufficient to infer
official participant identity/award. Native receipt still does not mean an
outcome was written.

No real owner data or proof packet is stored in Git. Separate private
artifact holds full exact current readbacks and source evidence pin. Local
offline validation using actual four typed rows and exact requests with
clearly synthetic native review envelopes passed 4/4; zero live native
approval calls. New synthetic tests cover wrong outcome, award/date/rank,
decision/AWM extra fields, mixed/subset/unpinned scope, unknown signed,
stale revision, lot, current row substitution, partial status and no retry.
39 combined Python3.15.3 unit tests and both genuine isolated HTTPS Chrome
positive fixtures pass: four fake native approvals for the pinned WON
fixture and five for submission; registry writes and real native calls both
zero. Candidate remains disabled unless separately independently accepted
and explicitly composed in the protected AMC release.
