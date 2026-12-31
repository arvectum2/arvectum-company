# Экосистема Арвектум — аудит портфеля, источников и зависимостей

**31.12.2026 · review candidate / read-only portfolio audit.**
Это вход для существующих AC-405/AC-407 и MC-T001/T010–T021, не новый
реестр, коммерческая стратегия, roadmap, очередь, решение владельца или
автоматическое закрытие. Факты из branch/source, actual runtime и owner
decision различаются. Нативные ID/доказательства сохраняются.

## 1. Какая карта является канонической

| Источник | Роль | Проверенное состояние |
|---|---|---|
| [Strategy v2.0](../business/COMPANY-STRATEGY-v2.0.0.md), [решение](../governance/decisions/DECISION-2026-09-18-STRATEGY-2.0-APPROVAL.md), [стратегическая карта](../roadmap/STRATEGIC-ROADMAP.md) | Утверждённая коммерческая логика, sequence SR | 18.09 Approved: Work (buy the work) и AI Company (own capability), OS отдельная нейтральная платформа. AI Company не отдельный repository/node. SR-1 current, SR-2+ требуют paying-customer/reuse доказательств. |
| [PORTFOLIO 1.1.0](../portfolio/PORTFOLIO.md), [AC-301–307](../portfolio/AC-301-PORTFOLIO-IDENTITY-BOUNDARY-OWNERSHIP-RECONCILIATION-v1.0.0.md) | Восемь governed commercial nodes | PORT-001…008 не равны AMC monitoring inventory. POS-003 steward AM0–2 внутри approved scope; AC302 закреплял PORT001–007, Work добавлен позднее по own footprint. |
| [Company ROADMAP 0.63](../roadmap/ROADMAP.md) | Текущие бизнес-обязательства/операционный приоритет | §13 17.12 supersedes discretionary WIP: AWM P0, TA/AMC P1, ARC continuity, DP/OS named consumers, другие maintenance/evidence trigger. M5 AC505 external-evidence wait; M6 AC607 conditional PASS, количественная экономика OPEN. |
| [MC001](../../specs/001-mission-control-roadmap-traceability/spec.md), [MC-T001…021](../../specs/001-mission-control-roadmap-traceability/tasks.md), [ledger](../../specs/001-mission-control-roadmap-traceability/traceability.json) | Existing cross-project traceability and review | 0/21 literal checked in canonical public source. §14 ROADMAP approves planning MC-T010…021 only; individual candidate/actual views not full portfolio acceptance. |
| [SW002](../../specs/002-owner-project-source-watch/spec.md), [tasks](../../specs/002-owner-project-source-watch/tasks.md), [watch runbook](OWNER-PROJECT-SOURCE-WATCH-2026-11-21.md) | Company source metadata supplement (not status source) | RT source 12/22 literal checked, dated 22/35, physical narrow installation/negative test and Git-first manual PASS; natural continuity and current authoritative review separately. 5 exact overlapping source paths delegated OS WSF07A. |
| OS [canonical roadmap](https://github.com/arvectum2/arvectum-os/blob/d3cdb8e014f416ad3c969413d6ddbeb3bb72d523/docs/roadmap/ROADMAP.md), [AES-001](https://github.com/arvectum2/arvectum-os/blob/d3cdb8e014f416ad3c969413d6ddbeb3bb72d523/docs/governance/ARVECTUM-ENGINEERING-STANDARD.md) | OS contracts, neutral capabilities, architecture/evidence gates | Roadmap3.04 Phase0–9 bounded complete, M10-alpha PASS; P10.07 actual genuine action WAITING, final P10.08/R35/R36/M10 separate; P10.10 HUMAN partial. Productive Workspace technical operational receipts in WSF, not full external production/adoption. |

Git observation: both public GitHub and GitVerse main agreed ex ante:
Company `df4b60eaf085707c58b00c838c4e19240d6069c9`; OS
`d3cdb8e014f416ad3c969413d6ddbeb3bb72d523`. Company local main
`5a241ab58435698a59957a9dfdc3889e646724c5` diverges 82 local / 20 remote
commits from merge-base `cf2a8f7ce3d099961113139ece3885738cc2e6ac`;
original dirty governance checkout preserved. Local-main presence
registry and operational changes are **not** public-main artifacts.
OS local GitVerse remote-tracking ref was stale, not actual mirror
divergence (both remote reads agree). Do not reset, force, cherry-pick
or merge either history based on this audit; reconcile exact approved
source and deployed bytes separately.

## 2. Crosswalk: existing portfolio versus AMC source inventory

The [22-project queue projection](OWNER-WORK-QUEUE-PROJECTION-2026-11-20.md)
and [MC source supplements](MC-PROJECT-SOURCE-SUPPLEMENTS.md) retain 22
original identities and add AWM separately, yielding 23 review cards.
The local-only Company main `5a241ab58435698a59957a9dfdc3889e646724c5`,
`tools/company_mc_repository_presence_registry.py:REPOS`, is an exact
source locator, not proof this commit is publicly reachable. It explicitly maps
all 23 labels; its private raw receipt is not published or read here.
The OS [registry_061 source](https://github.com/arvectum2/arvectum-os/blob/d3cdb8e014f416ad3c969413d6ddbeb3bb72d523/reference/python/workspace_app/company_project_registry_061.json)
still has 10 identities (Company, OS, PORT-001…008), not a complete
portfolio review denominator. Registry path correction must go via
the existing MC/WSF gates.

| AMC review identity / repository | Governed scope or source interpretation | Critical next verification (recommendation, not task admission) |
|---|---|---|
| Arvectum Company / arvectum-company | Company strategy/governance; not PORT | Reconcile divergence, AC505 actual paid/customer evidence and M6 actual economics; AC405/407. |
| Arvectum OS / arvectum-os | Platform; non-product authority | P10.07 real action gate, current WSF owner-use/recovery and active contract/expiry, SF draft separately. |
| Tender Agent / tender-agent | PORT001 A2 anchor, P1 current, named DP consumer | Actual admitted acquisition→canonical review→AMC, source coverage/tenant and revenue evidence; old STATUS.md not full roadmap. |
| Discount Parser / discount-parser | PORT002 continue historical A1, frozen absent renewed demand | Client loss/reuse-only; separate material review before new build. |
| Proxy Launcher / proxy-launcher | PORT003 B1 named trigger, supporting utility | Active iOS release gate and supported distribution; other platforms held, not growth lane. |
| Creative Test Agent / creative-test-agent | PORT004 B2 customer/design-partner trigger | Current named customer/acceptance; 27.12 old locator 404, current public locator observed; zero checkbox rows not zero work. |
| Калькулятор закупок / tender-app | PORT005 contained reference | Held identity, no current feed/canonical locator in old OS registry; no autonomous activation. |
| Doors Parser / doors_parser | PORT006 contained reference | Repo reference, no verified native board/current obligation; not retired. |
| Data Platform / data-platform | PORT007 named consumer overlay, no speculative material build | Current canonical DP choice/dependency evidence and consumer release, no second search/index. |
| Arvectum Work / arvectum-work | PORT008 Discovery, commercial engine A | AW-060 go/pivot/stop after paid demand, no marketplace by strategy alone. |
| AWM / arvectum-web-maintenance | Separate P0 contractual project (not automatic PORT) | Actual contract/support/backup/SLA/recovery and economics evidence; keep own authoritative roadmap. |
| Музей Хлеба / musbread | Specific client work/obligations, not PORT | Exact contract/acceptance/payment/deadline and current product source, not prior 20.11 status. |
| Балтика / deal | Client opportunity separate from DealForge in same repo | Outcome/paid acceptance via exact case branch and customer evidence; don't inherit general Deal roadmap. |
| DealForge / deal | Product/code source distinct opportunity | Actual status, customer-fit and role; no duplicate count with Балтика. |
| ARC / desktop-commander | Internal continuity and authorized access | Per-device availability and exact operation authority; not universal execution or arbitrary bypass. |
| Arvectum Skills / arvectum-skills | Protected internal skills/policy | Authorized private source only, exact approvals and no self-promote. |
| Infrastructure / arvectum-infrastructure | Internal continuity, not growth by default | Actual disk/backup/UPS/connectivity and authority, separate hardware/cloud spend. |
| MAX2TG / max2tg | Maintenance/continuity, SaaS later only evidence trigger | Current delivery and restore proof, no new commercial deployment from QA. |
| Compliance / compliance | Bounded experimental audit service | Real legal/technical source/evidence and paid use before scale. |
| Arvectum Tools / arvectum-tools | Family, not separate PORT per app | Source each app, current maintenance/pause and actual distribution metrics. |
| 1С Lab / arvectum-1c-lab | Isolated lab, historical access gate | Exact allowed source and real lawful access; no live connector admission from sandbox. |
| Brand Identity / arvectum-company design branch | Design work, separate source scope | Current exact design branch/owner decisions; Company main not design branch. |
| Корпоративный сайт / arvectum-site | Company marketing/public presence | Exact deployed site/SEO/leads and upkeep charges; repo ≠ deployed. |

Sionika is an independently scoped data/business context; do not assign
its private procurement or revenue to Arvectum based on a chat or a
shared source. AI Company is the Company offer, not a 24th project.
Tools What/Where/ChickMark/Pushkin/Photo Resize etc remain subviews/named
source scopes; retain IDs also when paused. Active task totals require
a declared non-overlapping unit per project; native marker/source line,
queue reference, milestone and real acceptance are different units.

### Проверенный текущий реестр 23: наблюдение, не утверждение

В наблюдавшемся локальном repos 19 разных каталогов соответствуют 20
названиям (DealForge/Балтика один repo, разные scopes); Work, MAX2TG,
калькулятор отсутствуют в этом каталоге, а не в экосистеме. Actual GH
Work `64cb911`, MAX2TG `a195bab`; Calculator remote unavailable, held.
Все восемь PORT-узлов присутствуют в AMC23. Дополнительные пять локальных
каталогов вне AMC23: ARP, Sionika-sales, TA historical clone
(tender-agent-r9baseline same origin, не самостоятельный product),
prognozator unclassified; disser — личный, исключён, не изучался.
GitHub org list 23 repositories; удалённый без локального каталог
`arvectum-landing` `08813b3` с заявленной целью arvectum.com —
кандидат на сверку с Corporate Site, не автоматически лишний product.

Фактический AMC owner view GET200: 23 anchors, 29 valid internal links,
без duplicate. 23/23 dated repository presence 27.12 и source evidence
разные слои. Watch31.12 09:15: 22 projects/35 refs, 5 OS delegated; expanded pair 43 refs also confirmed same 31.12 cycle (+8 refs across 7 projects), static presence27.12 still says awaiting pair (dated display mismatch). Legacy35:
9 incomplete/5 unscoped/4 unchanged/3 review/1 TA changed.
P1 49/49 local dated boards across seven projects with same observation clock; private31 historical boards (Skills28+Infra3) overlap, do not sum. Actual MC 21 tasks all OPEN dated27.12, not current readiness. Actual milestone остаётся UNKNOWN_NOT_ASSESSED:
наличие repo, task board или ссылка не означает active execution, full
coverage или business completion.

## 3. Dependency and governance reconciliation

Approved [AC-305 v1](../portfolio/AC-305-CROSS-PRODUCT-DEPENDENCY-AND-OS-CONTRACT-RECONCILIATION-v1.0.0.md)
and [Owner decision](../governance/decisions/DECISION-2026-08-21-AC-305-APPROVAL.md)
(August c27973c4 proposal, cross-review369c42f8, P6.02 locator95f32a26)
record no evidenced hard PORT1–7 dependencies at that historical baseline.
PORT5→PORT1 selective reference; Discount/Doors extraction pattern evidence,
Proxy standalone. PORT1 OS P6.02/P8.03 provisional CAP001+004; PORT2 P6.06
CAP004; PORT4 P8.06 optional CAP004; no OS dependency inferred for other
PORT nodes. October named-consumer DP/TA/mobile overlay changes prospective
investment focus, **not** past approval. Later actual TA/DP/AMC source
interfaces must be reviewed as declared concrete dependencies. ARC,
infrastructure, encrypted SSD, auth, Git mirrors are shared operating
support, not universal business code dependency. OS platform contracts
only through governed Product Contract; product owns product semantics.
No hard integration based on repo similarity or common owner.

OS [CAPABILITY-CATALOG](https://github.com/arvectum2/arvectum-os/blob/d3cdb8e014f416ad3c969413d6ddbeb3bb72d523/docs/architecture/CAPABILITY-CATALOG.md)
is Deprecated informative pointer; [active catalog](https://github.com/arvectum2/arvectum-os/blob/d3cdb8e014f416ad3c969413d6ddbeb3bb72d523/docs/catalogs/PLATFORM-CAPABILITY-CANDIDATE-CATALOG.md)
CAP001 document/artifact, CAP002 memory/knowledge, CAP003 search projection,
CAP004 audit/reconstruction Incubating/Provisional. No platform lifecycle
promotion from integration, generic scheduler, broad connector marketplace,
public SDK or product code. OS [INT-B1 planning baseline](https://github.com/arvectum2/arvectum-os/blob/d3cdb8e014f416ad3c969413d6ddbeb3bb72d523/docs/architecture/INT-B1-integration-portfolio-baseline.md)
ranks 1С, Bitrix24, amoCRM, SED/ECM, EDO, EIS, ITSM, IAM, bank;
INT-B7 waits actual endpoint/deployment/account; EIS in TA domain.
No external authority changes from this design baseline.

[AC-302](../portfolio/AC-302-PORTFOLIO-ACCOUNTABLE-POSITION-MAPPING-v1.0.0.md):
POS003 accountable portfolio steward; POS002 commercial, POS004 engineering,
POS005 finance, POS006 security/continuity, POS001 executive. No invented
Assignment. [AC-405](../portfolio/AC-405-PORTFOLIO-MODULE-PRIORITY-REVIEW-CADENCE-v1.0.0.md)
event first, monthly exceptions, quarterly integrated revalidation; no
routine commit-based business decisions/notifications. P0 temporary ≠
permanent PORT reclassification. AM4 Nov14 review-by Dec14 is a historical
authority checkpoint; no current automatic merge allowance inferred.
WSF historical expiry Dec17 documented separately, verify current admission
rather than use old UI PASS as perpetual authority.

## 4. Closure model and duplicated/dangling plans

AES-001 §6 DONE 100% requires all applicable 11 gates: (1) actual
implementation; (2) tests added/updated; (3) required tests PASS;
(4) required CI PASS; (5) docs match; (6) no accidental staged/untracked;
(7) canonical repository; (8) canonical integration; (9) evidence retained;
(10) roadmap/status updated; (11) next action defined. Missing mandatory
criterion cannot be hidden by owner accepting noncritical release risk.
Scope/authority, independent acceptance, real customer/payment/restore
are additional applicable evidence gates, not replaced by green CI.
Report **designed**, **source implemented/IA**, **integrated/released**,
**actual deployed/use/source receipt**, **business/contract accepted**
separately. Unknown/stale never false zero.

- Company MC001 and OS WSF05/Mission Control overlap in view, not state:
  Company owns AC401–407 and project facts, OS consumes exact admitted
  source. Existing MC-T010–021 already plans all-project standard/id/edge/
  status validator/one watcher/readside/CI/IA; don't invent parallel
  registry/roadmap. AMC separately runs owner view (not new Company
  records or approval service). Exact source/module mapping needed for
  every live release, especially divergent Company local main.
- Company's source watcher and OS physical collector previously overlapped
  5 exact paths. Existing Git-first dedupe design and physical dated
  repin retain 22/35 original references, 8 OS fixed locators, 5 delegated,
  30 supplemental, 43 expansion not automatically admitted. AWM keeps
  separate native monitor/projection. Consolidate proof and freshness
  through existing MC/SW/WSF contracts, never add second scanner or
  infer operational state from branch commit.
- Old 8-node portfolio/10-node OS workspace/22-card queue/23-card AMC
  inventory are distinct views with known historic provenance. No
  replacement/new PORT by raw mapping; active subset and missing source
  path/ref/owner/coverage must be reconciled under AC301–307/405. Prior
  board counts cannot fill missing sources or be summed across layers.
- OS engineering Spec001 roadmap traceability 0/5 literal; Script-first
  Spec002 source 0/93 literal (80 task+13 gates) despite bounded reference
  evidence. Draft [spec](https://github.com/arvectum2/arvectum-os/blob/d3cdb8e014f416ad3c969413d6ddbeb3bb72d523/docs/engineering/specs/002-script-first/spec.md)
  maps S0/S1 deterministic, A1 intellectual AI, H1 required human, one
  executor strictly serial **within this feature**, not global Company
  independent work ban. SF122 1496 stock tests, 38fail/20err due recorded
  containment, 110 selected ok; full/hosted/operational gate not accepted.
  AWM is bounded pilot, existing scripts remain product-owned. Verify
  actual operation model/metrics rather than restart framework or claim
  ≥95% deterministic/80% token savings as achieved.
- [Continuous task execution](CONTINUOUS-TASK-EXECUTION.md) 09.12 permits
  independent admitted work parallel, minimum context, no pause merely
  after commit, no authority expansion. That is compatible with OS
  Spec002's scoped serial lane; don't interpret one as superseding other.
- Existing [legacy roadmap conservation](LEGACY-ROADMAP-CONSERVATION-2026-11-20.md)
  and [native review wave](SPEC-NATIVE-ROADMAP-REVIEW-WAVE-2026-11-20.md)
  preserve occurrences and historical IDs, not normalized tasks:
  three legacy products + DP/Infrastructure/Tools 719 rows from earlier
  pinned sources; no automatic reopening/checkoff or 719 actual tasks.
  Current source differences require exact diff and independent review.
- Company local-only Dec8 DP canonical decision, portfolio edits and
  local 82-commit lineage remain unmerged source context; public ROADMAP
  §13 explicitly preserves them unmerged. Separate exact publication
  decision if still applicable; don't overwrite or assume absence of
  product from missing public source. AEC001 existing read-only stack/Git/
  CI projections retained, not new ecosystem implementation authority.

## 5. Priority integration gaps and next decision sequence

1. P0 obligation and continuity: AWM actual signed scopes, paid acceptance,
   backups/restore, SLA and recovery; root source/runtime receipts
   separately; ARC privileged operation gates and independent copies.
   AC505/M6 evidence review only, no auto closure from one customer site.
2. P1 TA + DP + AMC: canonical shared metadata/source identity/revision
   while AMC projection/readside filters/policy preserve tenants; no
   duplicate registry/provider worker. Current Finite DTR only observed
   scope; natural data freshness and authority measured.
3. Existing MC-T001/T010 inventory: reconcile public/local refs, active
   sources, private authorized paths and historical project locators;
   preserve 23 review identities and AC305 approved dependency edges.
   Then T011–T014 validation of stable non-overlap ID/schema/state,
   T015/T016 controlled migration/observer dedupe, T017–T021 actual
   dependency/coverage/freshness and independent operator acceptance.
4. P2 reusable scripts/capabilities within admitted consumer boundaries:
   quantify owner time, direct expenses, quality, natural cycles, restore,
   contractual outcomes. S0/S1 beyond AWM only on actual proven need;
   A1/H1 explicit residual/human authority.
5. P3/P4 only evidence-driven: Work paid-stream/growth trigger, AI Company
   paying customer, further OS integration from real contract, dormant
   projects maintenance only. Source availability ≠ resource/budget
   approval, no new sales/financial/production work in this audit.

## 6. Evidence by application/service contour (31.12 point-in-time)

| Project/source | Repository / exact observed status | Evidence and remaining gap |
|---|---|---|
| AWM | main `f755fba2`, accepted operator integration branch `00063d3` (local/GH/GV, not main); 117/178 formal | Actual owner requests 16:03 and provider/DIPI pair 17:43 independently GO, 5 sites including 4 contracts. DIPI 20/256, files+DB pending; natural GMZ/MRC/KCSON 01.01 pending. Restic three empty, KCSON 5 historical; GMZ F01 source `87cb36f` GO only. SLA/monthly/independent copies/recovery remain. TA win→explicit AWM_PREPARE draft, service operations AWM, AMC readside. |
| TA | main `dfa65110` verified both remotes; current native `41d24ddf` PG19 schema133 gen9, accepted `8211301c` not deployed; Docker `89d4bb43` API/worker older 17.10 contour, DB binding compatibility UNKNOWN | Literal 16 spec task boards 21/154 checked, 133 open; 015 1/7 old 145-field v1.1 vs actual v1.2/175, 016 0/15 despite partial owner service. 120 procurement/4 contract count dated, not refreshed here. Actual DTR DATED_ARCHIVE_ONLY 77/78 27–29.12 as-of29.12 03:09Z, 44 10/14, 223 4/6, one match limited, STOPPED_OWNER_OR_REVIEW. Separate R4 inactive stage 4/16 1 pending11 missing1312 docs, no registration. Full ordinary-chat E2E not proven. |
| Data Platform | main `34447d4` parity; DP actual reusable acquisition/extraction/index/search process, no full passive catalog | TA domain authority and DP generic index/source custody only. Passive architecture doc branches TA `fd3f328`, AMC003 `f3ac6e1`, DP `0b2598c` source-only. No new database or profile-driven second collector; country coverage requires exact official admitted source throughput+retention, not just bigger quotas. |
| Sionika Sales (outside AMC23) | local `822c6a2` one docs commit ahead of GH/GV `e05995e8` | SS002→003→005/006→007→009/010 buyer/CRM distinct private source/lifecycle; earlier PG16 prototype migration, current PG19 goal / runtime/backup/DB binding UNKNOWN. Spec004 PostgreSQL / SS-007A T005/006 open; SS-004 competence is Spec002 (ends at T005). Propose owner review/admission of distinct project/source scope; no automatic 24th row, no peer tenant leakage or duplicate procurement corpus. |
| DealForge / Балтика | Deal repo GH/GV `e3848ee` four source/SpecKit/CI/docs ahead of local `a4ec754`; Baltic distinct case branch | scaffolding/rights S0 gate, actual ROI/rights/deployment not established. Buyer RFQ/savings distinct TA supplier-side, DP reuse readside. |
| Compliance | `fce41cc` source parity | Static/CLI/synthetic/own-site smoke only. EG004b2 real domains + independent penetration test public NO-GO; AC02/03 open. DP generic adapter not compliance authority, old billing architecture vs DP roadmap explicitly excludes commerce. |
| Corporate Site | local `98a5c217`, actual GH/GV main `eca91f0b1a99b7d669ca9dc4188068220dcc92ce`, static+PHP REG | Own 148-file backup/AV and isolated restore evidence. Dated 30.12 encrypted Beelink off-device pair and 148/148 returned-file independent GO (AWM docs/evidence/AWM-RESTORE-OFFDEVICE-2026-12-30.md); not full service/DB/RPO proof. Current plain generation restore NOT_VERIFIED; automatic/current off-device and owner-independent restore not verified; source-prod parity unknown (actual remote heads verified separately). |
| Музей Хлеба / musbread | local `e1504385`, origin tracking `d1995dc` ahead5, GV tracking `4550749`; actual both remotes `c3634aea730efa5d396b62717e3dbf3d8528c5a3`; dirty431 incl untracked | 325 roadmap atoms: 85 checked-not-verified/118 partial/122 open. Signed obligation dated7.12, actual receipt/acceptance/payment not established. Read contract/operations and customer acceptance before further coding; no claim of breach. Client project distinct from Pavlovsk GMZ AWM. Both Git histories/work preserved. |
| Brand Identity | Company design branch local design `67025526cca8d5b1bc7d4a1a39ea945a7f4f580b` +27 vs actual GH/GV design `f7e88be6a696f1bde99f9c4e28995fa0d3d47fb`, four untracked, no local main | BR05+ incomplete, preserve private asset/approved version linkage; Company design workstream, no separate commercial node. |

These are attributable narrow observations, not new operational runs or
full metric closure. Short source pins denote observed Git commits, not
current business state. Source paths remain the native project roadmap
and previously approved exact release/evidence contracts; private
customer directories, credentials and raw receipts omitted.

### Secondary projects — distinct reference, customer and release gates

| Identity | Current source observation | Appropriate evaluation/next condition |
|---|---|---|
| Discount | local `34217cb` vs actual GH/GV `67ffb303` | August delivery / October docs hardening does not negate September client departure, zero realized revenue and no current acceptance; freeze new discretionary build. DP generic extraction pattern externalized, no automatic product merge. |
| Doors | local `ae0dbcf` vs actual GH/GV `48d7cf1` | 182/182 lines includes 32 review placeholders, 3,691 extracted rows; zero prices, no WordPress upload. Contained reference, no active collector implied. |
| Creative | local `aeae858` vs actual GH/GV `161e27f0` | Roadmap A–D complete source, E held on client data, lane 4/7; CTA-PILOT-PREP-003 synthetic only; actual external pilot unknown. |
| Tools | local `d0a6b37` behind6 vs actual GH `7f88432`, GitVerse ref absent | Public RU App Store listings confirmed 4/4 (Photo/PDF1.0.4, Pushkin1.0.3, Ухват1.1.2, ChickMark1.5.3, Oct27–28). New features/metrics not independently verified; Where paused. Restore mirror/ref only after approved reconciliation, not inferred absence. |
| Proxy | local `e4818e1` vs actual GH/GV `a37beb0`, local behind2 | Review exact iOS release/QA/distribution scope; not a hard ARC dependency. No promotion of paused other platform work. |
| Work | actual GH `64cb911` | C1 100/100 +91 salary +8 clusters research, C2 internal prep; outbound not approved. 1C/EDO/catalog/shipping work lanes only; actual paying demand unknown and AW-060 remains. |
| Calculator | historical held Git reference, GH unavailable | KEEP_IN_PLACE, no current canonical feed, contained. Not proof of deletion or retirement. |
| MAX2TG | actual GH `a195bab` | Personal bridge dated works; multi-user prototype P2.2b/c open, fresh actual delivery/restore test not established; maintenance/continuity. |
| arvectum-landing (outside 23) | GH `08813b3` | Same declared arvectum.com purpose: candidate overlap with Corporate Site, reconcile published domains and owner intent; no retirement/merge. |

### TA — preserve original architecture and all stage lanes

Historical [source adapter contract](https://github.com/arvectum2/tender-agent/blob/dfa6511037d7fdab2c247e9c6b4bf73a1e1b6b82/docs/roadmap/TA_SOURCE_ADAPTER_CONTRACT_20261120.md)
blob04070e46 already defines discover/detail/attachments/extract/index/outcome,
source namespace identity and receipts; local SQLite fixture not production.
[TENDER_AGENT_UNIFIED_SOURCE_PIPELINE (18.10)](https://github.com/arvectum2/tender-agent/blob/dfa6511037d7fdab2c247e9c6b4bf73a1e1b6b82/docs/roadmap/TENDER_AGENT_UNIFIED_SOURCE_PIPELINE_2026-10-18.md)
blob5522e0aa and [storage policy (16.10)](https://github.com/arvectum2/tender-agent/blob/dfa6511037d7fdab2c247e9c6b4bf73a1e1b6b82/docs/roadmap/PROCUREMENT_LLM_STORAGE_POLICY_2026-10-16.md)
blob4d0dd8b9 already prohibit second DB/corpus-v2/copy of originals.
Old PG17 wording historical, actual native PG19/schema133 separate.
[Full corpus research (14.10)](https://github.com/arvectum2/tender-agent/blob/dfa6511037d7fdab2c247e9c6b4bf73a1e1b6b82/docs/architecture/TENDER_FULL_CORPUS_RESEARCH_V1_2026-10-14.md)
covers ALL original **documents per selected procurement**, not full
marketplace listing census. Passive metadata across admitted source
scope versus complete case evidence/selected AI are two different
denominators. Don't run expensive LLM against unfiltered all-market data.

| Native Spec ID | Literal marker census | Gate preserved |
|---|---:|---|
| 001 Power | 7/18 | passive evidence, no new submission/transaction |
| 002 governance, 003 lifecycle | 0/28, 5/5 | historic IDs preserved, lifecycle source checked does not prove actual current operations |
| 004 runtime DTR | 0/4 | dual natural runtime 3 consecutive cycles +7 UTC days KPI p95 search≤1500, ingest≤10000 n≥40; HOLD |
| 005 PITR,006 originals | 0/4 each | TA→DP actual natural refresh/retry/restore and original identity/document evidence |
| 007 SIBUR | 4/4 | historical 15,136 files: 8,094 indexed, 6,879 pending, 163 blocked; no live market completeness |
| 008 GEH | 0/4 | historical OCR/3 natural archives, current scope unproven |
| 009 internal pilot | 0/4 | web/iPhone/APNs and actual 004/006 dependencies |
| 010 commercial quality | 0/4 | APR06 human gold/independent actual metrics, APR05 paid/public off |
| 011 paper trading | 0/4 | simulation only, no transactions |
| 012 qualified source discovery | 0/3 | 15–20 real qualified prospects, depends 013 scope |
| 013 Arvectum,014 Sionika | 3/26,1/20 | shared DUAL00–05 and separate tenant/profiles, no duplicate source collection |
| 015 structured card,016 TA/AMC Chat | 1/7,0/15 | catalog version drift vs live scope, full real ordinary-chat AC17 open, strict owner decisions and explicit AWM_PREPARE |

21 checked/154 literal, not unique operational tasks. APR09/10/ARV069
deferred pending ≥100 comparable outcomes and benchmark. Accepted
source-only [TA013/014 passive delta](https://github.com/arvectum2/tender-agent/tree/fd3f328dca590c6e7b78b172a695ee957cede83c)
preserves DUAL gates and adds source-universe/immutable revisions,
one scheduler, local profile filter and tenant tests. AMC003/DP companion
source proposals need exact integrated/actual readback separately.

### Infrastructure, execution and protected skills

| Contour | Canonical/other source evidence | Current boundary and gap |
|---|---|---|
| Infrastructure | GH/GV main `724b631`; local `8ddf92c` behind4, source CI/fixture/rg change only per diff. `docs/ROADMAP.md`, `docs/PG19-OPERATIONAL-STATUS.md`, `docs/AEU-ROADMAP.md` | Native Spec001 trace; two Spec002 lanes: INFRA-TOOLCHAIN-01 17 open/whole gates and AEU profiles T001–023, overlapping prefix does not prove duplicate updater. PG19 historical migration GO, present TA PITR EVIDENCE_READY; DP receiver/source identity HOLD and custody HOLD. Retained registered pair 24+25Dec, earlier safe WAL8.57GB. Docker logical last log PASS00:48Z contents not verified today; host backup latest4 failures 28–31Dec, ARC online journal last attempt FAILED14:27Z. Diagnose/recover actual evidence P0, not blame all copies or speculate new platform. |
| ARC | canonical GH/local main `1ed7a0a`, docs branch `f9909e9` not GH; no GV configured. `EXECUTION_STATE.md`, Spec012/013 Q37 | C09_B2_R1 22.12 blocked30/F02 rollback HOLD; Q37 bounded R3 PASS/R4 PARTIAL/R5 NOT PASSED. Current Mac mini D2 enabled, Beelink online distributed but independent connector REAUTH_REQUIRED, Air/Windows offline. No universal parity, no authorization bypass. |
| ARP (outside AMC23) | GH/GV main `28373db` initial, accepted branch `439d98f` both mirrors 29 commits ahead; README/ROLLOUT and migration artefacts | Offline signed portable grants/migration; physical two-host/key/custody/native inventory/rollback cohort OPEN. Shared resource lease/fencing after native ARC+MAX2TG adoption, not permission override. Existing runtime limits maintained; trusted Python3.12 intentional exception, qualify 3.15 with proof. Consider identity/source admission separately, not new PORT automatic. |
| Skills | GH/GV main `8c75ed2` vs local `0c14318` dirty3; registry/ROADMAP | Protected source registry 5 published skills, installed private IA/lab differs; AS040–043 fixture, AS044 corporate docs blocked, AS070 commercial NO-GO, AS081–084/089/092/093 open. Advisory/proof tools do not authorize external action. Keep protected source and installed exact hashes distinct; no self-modification. |
| 1C Lab | local master `70297db`, no configured remote | Isolated review, not canonical product main; no technical access work without actual lawful authorization. |
| Tools/Proxy | Tools GH `7f88432` vs local `d0a6b37` behind6, GV absent; Proxy GH/GV `a37beb0` vs local `e4818e1` behind2 | Consumer Swift monorepo, App Store listing actual vs dated source roadmap; named demand only. Proxy PORT003 trigger-only, not forced network transport for ARC/DTR. |

Precise scope drift matters: backup log PASS, evidence-ready PITR, local
archive presence, verified restore and independent custody are different.
No pipeline failure above was repaired or replayed during this read-only
audit; protected originals and evidence retained.

## 7. Карта взаимосвязей (проектная, не новые обязательные зависимости)

```text
Company: strategy / obligations / finance / governance / decisions
   ├─ Work (buy completed work) ──────── paid-stream and AW-060 gates
   └─ AI Company (own capability) ───── real customer / deployment gates
           │ optional proven reusable capabilities, Product Contracts
           ├── TA (supplier procurement domain) ── explicit owner AWM_PREPARE
           │       │ source evidence + selected documents              │
           │       ├── DP generic acquisition/index/search             ▼
           │       └── profile/owner decisions ───────────► AWM contract/site operations
           ├── DealForge buyer-side RFQ ── distinct case Baltic
           ├── Creative/Compliance and other trigger-driven products
           └── OS neutral governed execution/records/audit (only admitted scope)

Public or tenant-entitled providers → DP/TA exact source scope/corpus
  → local profile/qualification/typed register → AMC corpus readside aggregate
  ↑ source permits and separate evidence                       ↑ AWM monitoring
  │                                                             │
  └───────── ARC / Infrastructure / ARP / Skills support ──────┘
              shared operational support, not universal hard business dependencies
```

AMC corpus aggregate is read-only for the passive corpus; the existing
typed owner registry writes remain available through the TA service layer,
with its existing authority and audit.

Sionika Sales buyer/CRM scope remains a distinct private tenant contour;
shared public source metadata only when admitted and separate owner
decisions. DealForge is not TA's second supplier registry; its gated
S0 scaffolding/CI vs S1–8 planned, DP evidence extraction and possible
Discount adapter require IP rights gate. Paid pilot evidence: two actual
savings and ≥1 paid/contract pilot; Baltic local case not actual
production. SS001/002/004/007/007A IN_PROGRESS, SS003/005/006/009/010 OPEN
as recorded source states. 1C: isolated review exact
`b9939c54a8e6369e288e3f7d7a6bcb375fb7e7` branch
`docs/spec-kit-local-linkage-20261120` vs local master70297db, no remote.
Corporate landing README targets same public URL as Corporate Site:
owner ownership/production-source reconciliation, do not delete.

**Prioritization follows §5**: protect contractual/backup and
governance evidence now, then TA/DP/AMC existing source consolidation,
then existing MC roadmap unification; optional product/OS reuse only
from measured named need. Audit identifies prerequisite decisions;
does not commit resources, authorize work, retime observations or
change task states.
