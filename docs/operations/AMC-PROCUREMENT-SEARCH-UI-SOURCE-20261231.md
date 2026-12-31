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

### Limited DTR table filter (source-only interim slice)

The existing owner DTR section can filter the latest verified, dated shortlist by title/notice number, law, and maximum confirmed RUB price; this is **not** the general catalog search. The server authenticates the owner before reading the same validated archive, accepts only bounded `dtr_q`, `dtr_law`, `dtr_max_price` GET parameters, displays matched/total eligible rows, excludes unknown prices only when a price ceiling is selected, and never changes the DTR coverage, prior historical table, private registry or Sionika. An unverified archive does not acquire a zero-result claim. The root-page GET form is scriptless, same-origin, no-store, with no mutation route. No new data source, provider call, authority, or database write. Actual native V7 preimage HTML was separately previewed without activation; canonical source and native deployment remain separate.
