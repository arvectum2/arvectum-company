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
