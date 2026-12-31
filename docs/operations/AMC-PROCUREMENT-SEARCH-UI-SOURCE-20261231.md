# AMC-003: отдельный интерфейс поиска закупок — source/fixture checkpoint

Base: verified Company GitHub main d40610555a05d8e3ff603967070cb86b82df4b05.
This is an isolated F4/T02/T05 source slice, not production or a completed AMC-003 stage.

## Entry point and contract

Optional owner-authenticated GET /procurement-search in the existing
company_mc_owner_server handler, adjacent to the existing private registry.
The default CLI and admitted native composition expose no search port; a direct
owner request receives an honest unavailable response. With an explicit fixture
port only, the root and private-registry navigation link to the search page.
No change to registry records, decisions, contract/AWM handoff, DTR ingestion or
provider calls. No organization from URL, no public access, no new database,
demo endpoint, private register-as-corpus or fallback.

Consumer query shape matches TA source candidate
6110422476cbd3776465b103b84a79cde3d0d9d9,
src/tender_research/catalog_query.py. Laws, native methods and region labels
are multi-select OR within group / AND between groups. Source exact label;
buyer substring, INN exact, title/native number text, decimal price bounds
only with explicit currency, Moscow civil dates converted to inclusive aware
UTC bounds, explicit unknown-fields AND selection rejects known/unknown
conflicts. Offset/limit is not a stable snapshot cursor. No client-domain
filtering: only the typed producer response is rendered. Bounds, exact
injected owner binding and query echo, finite admitted counts, unique ordered
IDs, unknown counts and matched-scope facet census checked. Wire decode accepts
the TA serialized Decimal/aware timestamp shape, not SQL or transport code.

Current upstream projection omits verified legal status, official URL,
immutable lot/revision and timestamp of source currency: status control disabled,
no official link invented, stored values explicitly not source freshness.
Unknown fields never substitute zero. No all-market claim even for an empty
finite/partial subset. Scope/read/missing and matched count displayed separately;
facet counts represent currently matched admitted subset, not self-excluding
facets and not market. The preview catalog choices come only from the injected
fixture port. A real scoped catalog/read API and ACL/revision/preset authority
must be accepted from TA/DP first; no default live organization presets.
No add/analyze action is enabled.

## Evidence

- CPython 3.15.3 actual owner loopback: 14 new tests, aggregate selected owner
  server/registry/analysis/home/tender/approval/service regression 64/64
  normal and -O with the existing fixture import path. Initial incomplete
  regression test-loader invocation failed two existing flat fixture imports;
  corrected harness only. Actual HTTP owner/foreign identity, GET only,
  default unavailable, typed filters, escaping, counts, no market absence,
  no registry commands, paging and native navigation tested.
- Exact TA source cross-contract probe: TA CatalogQuery.model_validate on AMC
  query_payload; real TA build_catalog_page on synthetic rows and admitted IDs;
  actual model_dump(mode=json) accepted by AMC page_from_wire. Five cases
  text/laws=2, Decimal exact bounds=1, unknown method/deadline=1, inclusive
  Moscow-day deadline=1, no matches=0. Every result scope3/read2/missing1,
  market UNKNOWN. Query field names equal. ARC receipt a76edb45.
- Actual isolated Chrome browser through the same synthetic loopback owner GET:
  widths320/393/768/1440, form submit and retained filters/chips, no horizontal
  overflow; synthetic screenshot hashes 4018630f5841ed2087c258b5da4abbb8aa3a0267731659b7ee26a201a4667fd6
  (393) and 03cc2f39eb1192f0f443bd8e189d46e0486a9a455268b7bac300e211a1a04779
  (1440), receipt aec9b3f08d54df1c379324768ce6a67799fc4be1b73b1a9d8de34cf522a402d2.
  Private synthetic evidence only. Chrome uses isolated profile, no external
  links, background network disabled, nonlocal proxy intentionally unavailable,
  and all non-loopback DNS denied. Initial fixture-only resolver and selector
  issues corrected before successful run. No actual procurement source calls.

## Remaining gate

T01 actual source/visibility evidence, T03/T04 TA/DP approved server scope,
revisions, authenticated read contract, document citations, stable cursor and
self-excluding facet counts remain OPEN. T02/T05 only source/fixture progress;
real owner UX and independent acceptance, authorized presets, legal status,
official links, ACL, real source/corpus completeness, readback, performance,
production/rollback and prior V7 parity remain OPEN. No task marker changed.

## 31.12 — exact native transport and owner/tenant admission plan (HOLD)

Company source main `c2270e44cc0a22a75b9192f19772b3ec7c6924a8`, tree `3acca5179a40a740297c165228a82a54442f0835`, contains independently accepted F4 query UI. Actual owner portal remains V7 (manifest `6484ed53bf7741055a195257e8a16a94fc3c94000ecb6008eee8eab220e332fe`, launcher `7417c8246fd04a17f37d6198b423f7e99729d4fff49e31ca8eed4fdcb3d5d46e`, portal plist `a1f6fb65cc62085cab745e627a08b5eaa5cf6b7921136a9ebc98b4529f62aeb7`); current launcher has no procurement-search binding, metadata job remains unchanged. Actual TA owner-chat/DTR interpreter binds existing native release `41d24ddf0be6b1636243b013193eb7e5ed05d270`: both new catalog query/service files absent, owner-chat `tender_search` explicitly means private register and `tender_market_candidates` dated admitted subset, not this corpus. No live route or actual new data access is established. The merged Company default source returns unavailable; do not equate that source behavior with a deployed V7 route.

TA exact source `5664bf43ac503f887643221014dc3a14da687757` implements `query_admitted_catalog(session, bearer_token, query, resolver)` with existing `require_tenant`, role/entitlement/legal checks, clean session, recheck and same-principal/current scope before/after; **no production resolver or registered route**. The missing resolver is TA's owning source-admission gate, not an AMC transport problem. No public corpus may be inferred from the contents of `procurement_tenders` or the owner register. The F4 two-tenant real-code wire fixtures are offline evidence only.

### Minimal pilot (existing interfaces, no new authority)

1. **Owner policy decision required:** bind the existing authenticated AMC owner/actor to the exact separately admitted TA SaaS tenant/customer/member and a current read-only catalog role/entitlement/token using TA's existing principal mechanism and current legal acceptance. AMC's `OwnerBinding(organization_id, actor_id, owner_identity_sha256)` is not TA's `TenantPrincipal(tenant_id, customer_id, member_id, role, token_id)`; never infer an equivalence or construct a principal from the URL/header in AMC. Arvectum only for the first admitted pilot; Sionika, restricted invitations and third tenant remain distinct, separately bound. No automatic SaaS enrollment, token minting, consent acknowledgement, paid entitlement, privilege broadening or credential display.
2. **TA producer precondition (T01/T03/T04):** owning TA resolver must read current authoritative source and tenant grants and bind only exact admitted canonical/lot/revision row IDs, preserving unknowns. Start with an explicitly authorized, independently evidenced finite public source/notice subset already held by TA. Do not select all rows, source labels or IDs supplied by the browser/AMC, use profile/registry fallback or call providers. Revoked/missing/ambiguous scope returns denial; admitted empty subset must be explicit, not market absence. Restricted/private rows require the tenant's own rights. DP document retrieval remains disabled unless the same authorized identity is bound to the exact permitted collection/document/edition with its own current grant; a structured-generation receipt is not source coverage.
3. **Constrained transport after producer admission:** reuse the existing native authenticated local service/channel where the exact new read operation can be separately admitted by TA; do not assume old owner IPC operations confer SaaS bearer rights. Keep token/tenant credential in the approved server-side custody, never in browser, ChatGPT, Git, query parameters or logs. TA obtains the principal on each request from its current auth and scope resolver; AMC sends only the existing typed `query_payload`. An exact admitted transport must bind response to that authenticated request and current source scope; unconfirmed binding, mismatched query/scope, timeout or denial returns unavailable with no rows/facets/counts. No direct SQL, independent source resolver, new registry, raw authority artifact or broad token in AMC.
4. **AMC consumer:** implement only the two `SearchPort` methods (`catalog`, `search`) around the admitted transport, reusing `SearchCatalog`, `query_payload`, `page_from_wire`, `verify_page` and the existing owner handler. `catalog()` options derive from the same authorized finite TA scope (existing unfiltered matched facets where fully proven; otherwise explicit unavailable/bounded unknown); separate catalog and query reads must not silently cross scope changes. No preset/official status/link/cursor until the producer proves them. Inject this exact port into the ordinary admitted native composition only when its owner/tenant/channel/scope evidence belongs to the protected current-registration artifact closure, matches the existing registry binding and is rechecked; no default live port or monkeypatch. Preserve all registry/analysis/approval/WON and existing V7 launcher/startup checks. The source-only `handler_for` optional port remains useful for fixture acceptance; no new parser is needed.
5. **Actual operator path after separate release admission:** AMC home / private registry → «Поиск закупок» → GET typed filters over admitted rows (read-only, no add/analyze or source calls). Independently verify actual owner results, finite scope/read/missing counts, unknowns, valid filters, wrong/foreign tenant and direct unauthenticated denial, revoked scope/identity, invalid query and unavailable service, no extra provider/registry/DB writes, existing V7/DTR/Sionika/registry/AWM parity and exact rollback. An actual HEAD/HTTP200 or synthetic fixture is insufficient. Preserve native release/preimages and no service restart until exact TA/DP+AMC candidate and separately authorized owner cutover; never replay a denied action.

**Disposition:** no safe inactive *live-data* package or active switch can be constructed from today's source alone. Existing merged read-only fixture UI is the prepared source slice. Next owner decision is the exact native principal/source scope for the pilot (not new broad procurement access), then TA's admitted resolver/channel and current readiness proof, then one constrained AMC adapter and independent actual owner readback. AMC-003 T01/T03/T04/T08/T09 and native release gates remain OPEN.

### Inactive source composition boundary

The optional `AdmittedSearchPort` reuses `query_payload`, `page_from_wire` and `verify_page`. Its only injected operation is the trusted native read callback: a per-call correlation ID and the existing typed query JSON. The typed return carries the verified current channel, the same correlation ID and query, and the unchanged TA page JSON. The channel binds the exact owner, independently admitted TA principal identity digest, TA admission receipt digest, and sorted exact admitted canonical IDs. The options come from the same unfiltered admitted projection; neither registry data nor default market presets can be used as a fallback. A changed principal or scope, foreign row, response mix-up, count contradiction or current-registration denial raises an unavailable result without exposing data.

The canonical composition accepts the callback only together with its separate exact native channel mapping artifact already pinned by `CurrentRegistration`; the default remains off. The mapping has no bearer or other credential. It is **not** an authority decision or a replacement for TA's current authentication/source checks. The eventual protected native adapter must derive the return channel from independently verified current TA principal and receipt, not blindly echo a proposed channel; a trusted callback may not be supplied by HTTP clients. No transport endpoint/credential/grant/production mapping is created by this source. Actual native channel and exact release admission are still prerequisites.

### Limited DTR table filter (source-only interim slice)

The existing owner DTR section can filter the latest verified, dated shortlist by title/notice number, law, and maximum confirmed RUB price; this is **not** the general catalog search. The server authenticates the owner before reading the same validated archive, accepts only bounded `dtr_q`, `dtr_law`, `dtr_max_price` GET parameters, displays matched/total eligible rows, excludes unknown prices only when a price ceiling is selected, and never changes the DTR coverage, prior historical table, private registry or Sionika. An unverified archive does not acquire a zero-result claim. The root-page GET form is scriptless, same-origin, no-store, with no mutation route. No new data source, provider call, authority, or database write. Actual native V7 preimage HTML was separately previewed without activation; canonical source and native deployment remain separate.

### Actual V8 acceptance (31.12.2026, 23:30 MSK)

Separate dated-table filter activation succeeded and was independently
read back: root and filtered owner GETs 200 (3/3 existing dated rows,
one exact combined filter match), malformed filter 400, direct unauthorized
403. Registry, project navigation (23 anchors), Sionika and AWM preserved;
metadata job unchanged, recoverable prior V7 retained. Private receipt
`50488e03…`. This is not a native admitted-catalog channel or market
coverage result. The admitted port remains inactive, with F4 and AMC-003
gates OPEN. No new provider/DB/TA/DP action.

### 01.01.2027 — admitted source/currency choices (source-only follow-on)

The existing V8 production dated table remains unchanged. The optional
canonical owner search already has law, purchase method, region, unknown
fields, price/date and exact source/currency query filters. This increment
makes the latter two discoverable: the same unfiltered **admitted** typed
TA response supplies source and currency suggestions, and any shown counts
refer only to the current matched admitted result. No added query/wire
fields, provider operations, registry, authority, stored filter or data
copies. Scriptless GET remains; suggestions are bounded to 100 displayed
values with an explicit note, and direct exact entry remains possible.
Non-round-trippable whitespace labels are not presented as choices. The
region filter is explicitly a stored source value; the producer does not
yet establish whether it means buyer or delivery location. Legal status and
currency of the source evidence remain unconfirmed; no official link or
live-market inference.

Mac mini CPython 3.15.3 targeted existing owner HTTP, admitted transport,
and dated filter regression 28/28 normal and 28/28 optimized; the added
HTTP checks cover exact existing query payload, suggestions escaped and
bounded, no register calls. Existing isolated Chrome loopback fixture
submits source and currency with existing law/text filters on 320, 393,
768, 1440 widths: 4 active chips, exact URL source/currency, no horizontal
overflow; result PASS, screenshot SHA256
`0efc0fb25cc0855eed11cb67497393e97909102825a53a3115d4f78353a74dfb`
(393), `6e6e4726a1b3cbf733f1f60ca4ab21a854c76f4ab6a6799a84671887530921d3`
(1440). ARC receipt c1f1d34a. Evidence is synthetic, not actual source
coverage. Separate TA passive archive observations (1112 notice editions,
1097 distinct numbers in 4/16 verified cells) are NOT admitted into this
projection and are not displayed as a current market. No changes to
production, catalog transport authorization, source status, database or
task closure. AMC-003 T01–T09 / F4 remain OPEN as applicable. Preset CRUD,
actual tenant/authority, source links, stable cursor and complete market
coverage still require their upstream contracts and independent acceptance.
