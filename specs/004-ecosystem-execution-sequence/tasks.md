# Tasks — gate sequence and native mapping

This is an ordered map, not a duplicate ledger. F0–F6 IDs identify coordination gates, not newly counted Product task atoms. Existing task statuses remain in native Spec Kit/roadmap; all gates here remain OPEN until exact criteria checked.

| Gate | Native work to execute, in order | Exit / handoff |
|---|---|---|
| F0 | Verify dated source baseline; reconcile canonical project/branch/worktree/remote head/runtime identity, unknown extras, authority and dirty/untracked preserving source. AEC001 discovery 001–008, provenance 022–031/041/048/069; MC-T001/T010–T016. Triage P0 backup and contractual evidence now; no reset or branch deletion. | EC-AC00. Dated audit baseline exists; exact dirty/mirror/runtime/ownership gaps open per audit. F1/F2 can start on proven scope. |
| F1 | Reuse existing AEC001 inventory, stack comparison 032–039, API/SDK contract 011/024/030, private output 040, CI shadow 082–093. Map actual repeated implementation and contracts; distinguish exact/semantic/third-party/intentional. Characterize first chosen two consumers before extraction; retain separate when no benefit or private authority differs. | EC-AC01. Candidate order and exact native task handoff; no source promotions on inventory alone. |
| F2 | Infra001/002 toolchain and AEU profiles; existing host runtime and backup checks AEC001 005/009/020/025/049/054/057–058/076/080; OS002 script-first. Inspect version/declaration/lock/env/runner/backup and native exceptions, unify only measured compatible utilities/profiles. | EC-AC02. Read-only diagnostics independent F1, actual adoption after matching source/behavior/ownership gate. |
| F3 | AEC001 013–018/022/081; reconcile local/mirror drift and accepted exact releases/worktrees without wholesale PR47 merge. Existing MC-T011–T021 (source/status validator, watch migration, readside/IA); prioritize real P0/P1 drift. Test one source/release slice with preimages, independent acceptance, no automatic production. | EC-AC03. F1/F2 joint decision; confirmed source/runtime mapping and exact implementation release gate, unknowns not promoted. |
| F4 | TA013/014 shared corpus amendment, TA015/016, TA004/005/006 and DP001; AMC003 + existing MC collector/readside. Start official source/type/region/namespace admission and corpus replay/identity revisions, one durable scheduler, tenant tests, then existing query UI. Separate full evidence for one case from full market metadata coverage. Actual ordinary-chat AC17 and recovery distinct from code/HTTP. | EC-AC04. One canonical source/readside and bounded actual coverage; complete denominator unknown until official inventory, no national ETA or full market claim from subset. |
| F5 | AWM011 plus existing SLA/contract/backup gates, current TA→explicit AWM_PREPARE, DealForge buyer RFQ/rights S0, Sionika Sales SS scope, OS002 contract consumption per actual need. Verify tenant/authority and no duplicate action; keep separate by default. | EC-AC05. Named consumer proof; no automatic new project admission or hard OS dependency. |
| F6 | AEC001 019–021/057–058/084/089 plus native restore/paid/contract gates, Company AC505/AC607. Verify actual natural cycles, backup custody/returned restore, SLA and operator use, contract acceptance/payment and measured ROI. Retire only through existing Product/Company approved gates. | EC-AC06. No false task closure from local tests, no automatic cleanup or source retire. |

## First work queue (initial audit inputs)

**BASELINE:** 31.12 portfolio audit accepted as dated source crosswalk; no live state transition from this document.

### F1 — initial exact module and contract inventory

- Existing AEC001 SDK pilot [10 mock cases](https://github.com/arvectum2/arvectum-company/blob/387b68694e875457eef94225b9bc357ae361aafd/specs/aec-001-unified-ecosystem/sdk-consumer-pilot.md): actual TA installed DP Python SDK 0.4.0 / Corporate Site vendored JS SDK 0.3.0 at source pin `d3417316`, 10/10 21.11 isolated mock. Search return shape intentionally differs; current actual auth/tenant/runtime/deploy not proved. Reuse existing DP SDK contract, not a new HTTP wrapper. Current release and real compatibility/economics still OPEN. Actual 31.12 reuse of existing offline harness: native TA installed PySDK0.4.1 (tag ab3df164, 4/4 files exact) + Corporate Site vendor JS0.3.0 and next DP PySDK0.5.0 source (tag 5d0cc15e7dbae36a26ee6e3c59b0099dd02dd9aa, entire sdk/python matches DP main34447d4) + same JS both 10/10 SCOPED_EQUIVALENCE, exact comparator 4ec71043b3072e670180e710777ad1b9aaed6172ce904135f136d161d71d9278. CP315.3, Node26.15.1, network denial probe. Source0.5 adds two structured_export methods absent native; existing common signatures matched. This is scoped real-client mock proof, not live API/ACL, runtime upgrade, production or savings.
- [Semantic overlap](https://github.com/arvectum2/arvectum-company/blob/387b68694e875457eef94225b9bc357ae361aafd/specs/aec-001-unified-ecosystem/semantic-overlap.md): TA SQL outbox, Creative explicit jobs/retry, MAX2TG UNKNOWN/no automatic retry differ intentionally. Compliance IP-pinned HTTP stronger than DP URL validation. KEEP SEPARATE; no shared generic retry/DB/auth/security module from name similarity.
- AMC/OS: actual Company pair collector 43→35 exact subset from one scan, five delegated canonical paths; eight OS WSF-07A locator definitions independently matched normalized registry digest `aa21ce…` (raw hash differs, not drift). Existing active AMC V7 seven watcher modules, existing selector/summary/pair/receipt and OS source access. OS depth1 content-read vs Company ancestry/path comparison: only common anonymous Git transport boilerplate is a potential two-consumer primitive, distinct response semantics/auth/custody/clock/limits remain. OS002 SF-013/015/030/031/061/100, Company Spec002 SW-R010/SW-T009 already cover this; no second detector, generic receipt format, or speculative change.
- TA 323 source module AST inventory in acquisition/provenance group: 13 duplicate groups found, strongest exact Requests/Playwright HTML text helper; narrow behavior-preserving existing import reuse underway in owning source branch. Exact TA candidate de744f2678cfcf1e42160699c2078b06cc83f7cf, 87 AST nodes duplicate normalizer eliminated via existing alias, net −11 production LOC, CP315 5/5 normal and optimized, independent review pending. AWM candidate d5338c3b5fc52a73a3dd880cdab297bdf39f01f9 reuses existing runtime.sha for one exact backup_delta SHA call, 13/13 normal/-O +40 equivalence vectors +36 existing contract tests, independent review pending. AWM evidence docs/evidence/AWM-FOUNDATION-REUSE-AUDIT-2026-12-31.md; deeper backup_bundle/backup_current common proof constructor vs GMZ/MRC distinct archive/SQL/custody retained; existing fixed_page_result shared (7 uses). DP parser/security/extraction/search != TA domain projection, DealForge and Sionika native adapters remain domain-specific. No source promotion or live state change.

### F2 — current infrastructure evidence and next exact gate

- Mac mini macOS 27.3.1 ARM64 host CPython 3.15.3/pip 26.3; Node 26.15.1/npm 11.21.3; Git 2.98 (Apple 2.54 separate); Docker client+daemon 29.10.2/Compose 5.8.1; PG19.0 client/server packages differ; Restic 0.20; ClamAV image 1.4.7. Affected runtime selection is not simply host PATH.
- ARC gateway isolated Node 26.15.0 vs host 26.15.1; SIBUR archive UV CPython 3.12.14 observed loaded, last exit 0 (not acceptance); intentional ARP qualified CPython 3.12.16; AWM old 3.14.11 plist not loaded; selected TA/AMC/DTR/AWM/PITR sampled 3.15.3. Distinguish declared target, installed version, interpreter selected by job, actually associated live release.
- Infra main `724b631`: existing `environment-baseline.toml` seven **candidate** profiles (PG19.0, Py3.15.3/transition3.14.11, Node26.15.0, uv0.13.14, Git2.56.1, Docker29.10.1), exception list empty; audit_environment schema1 candidate→UNKNOWN, approved exact/expiry/exception→PASS/DRIFT/EXCEPTION. Host newer is not DRIFT until target approved. Existing CLI lock20 pins uv0.14.0; separate CLI drift Deno/jaq/rustic/zellij/bottom and system SSH/curl/jq/rsync. Existing one registry/updater. Qualify exception, rollback and current three-host readback before claiming unified; Beelink independent reauth/offline devices remain separate gates.
- CI product lanes differ intentionally: TA3.15.3+3.11 compatibility, DP3.11–3.15/Node20–26 SDK, AWM3.15.3, Company governance Py3.12/Node22, OS3.12+3.15.3/Node24, ARC Node22 CI vs isolated runtime, Infra CI3.12, ARP trusted3.12/Node24. Only substantive byte-identical workflow in reviewed overlap TA+Company+OS `mirror-to-gitverse.yml` blob `252526dbed…`; same-basename alternatives differ. Existing AEC CI-quality shadow pins DP `b6a5755` + Compliance `fce41cc`, six static chain controls/26 fixtures, not reusable workflow or adoption. Current DP matrix changed; refresh pinned evidence/observe only. No homogenization or new collector.
- Docs-only Infra candidate e6169e3d3c88608bf6e6d3f71f192920ca1a9dc3, 6 files existing spec/plan/tasks/AEU/roadmap plus evidence, cli.py check 15 match/5 drift (CLI lock compare only; unapproved AEU candidates UNKNOWN), no policy/executable/task marker/runtime change. Independent review pending. Next authorized Beelink access, actual selected environment on three hosts, T003/T004 profile decisions through existing detection schema; Air/Windows offline, no current version claim. Start with bounded source-only profile/version/consumer reconciliation. Existing PITR/host-backup/ARC journal evidence gaps and P0 AWM recovery remain active; no service restart, backup deletion, or fake recovery from version readback. Actual changes require exact approved source and existing native controls.

### First eligible work, without wider rollout

1. Company F0/AEC001: reconcile actual accepted small extraction history (#51/#52/#53) against current main and remote heads; record module/source exact inclusion, preserve full PR47 and worktree. Reuse approved inventory/private output only; no new implementation of existing tool.
2. TA and AWM F1 separate narrow helper candidates already underway. Finish characterization/negative tests, source commit/mirror, independent acceptance and native task checkpoint; no common cross-project package until real two-consumer benefit. AMC/OS and SDK remain audit/readiness unless specific missing behavior is proved.
3. Infra F2: qualify existing candidate profile targets/expiry and concrete consumer exceptions with actual current readback, use existing audit_environment + cli-lock; distinguish actual runtime and installed versions. Update candidate profile evidence and exact declared-version/CI shadow pin only through existing scope; no package install/upgrade until owner-approved target and compatibility.
4. Joint F1/F2: choose one proven small source reconciliation in F3; no product runtime change until its own exact approved gate and rollback.

Action order: finish targeted F0 gaps for selected consumer → F1/F2 bounded tests → F3 only for exact accepted slice → later native gate. A HOLD must state exact prerequisite and responsible lane; don't invent fallback or duplicate observers. A change affecting multiple products belongs to its existing native owners, with one coordination checkpoint linking producer/consumer evidence. Do not count these rows alongside product task totals.

## 31.12 — independent source checkpoint (append-only)

- Spec004 planning itself independently GO; no F0–F6 transition or native task closure.
- TA `de744f2678cfcf1e42160699c2078b06cc83f7cf` exact source independently GO: 5/5 each normal/-O plus 1,008 differential cases each. No live/provider requests or deployment.
- AWM `d5338c3b5fc52a73a3dd880cdab297bdf39f01f9` exact source independently GO: 13/13 and 40 equivalence vectors each normal/-O, four actual call guards. No production backup/crawl or rollout.
- Existing SDK mock reuse: native Python0.4.1 + JS0.3 and source Python0.5 + same JS0.3, 10/10 each normal/-O, exact comparator `4ec71043b3072e670180e710777ad1b9aaed6172ce904135f136d161d71d9278`. Scoped offline equivalence only, no live API, upgrade, ROI or tenant/security claim.
- Infra docs `e6169e3d3c88608bf6e6d3f71f192920ca1a9dc3` independent HOLD on wording only: actual CLI check/plan/releases capabilities distinct from four approved-target actions. Correction and source-only observation adapter underway; no tool install or profile-policy activation. Beelink reconnect requested; Air/Windows offline, no current version evidence.

Next: preserve exact source/active runtime distinction; independent review of the particular Infra correction, then record result. No source main or runtime changes from this checkpoint.

## 31.12 — F2 corrective source checkpoint (append-only)

- Infra documentation correction `d06df462` / tree `87effd8d` independent GO, mirrored ancestor: CLI actual check/plan/releases capabilities separated from approved-target actions. Earlier wording HOLD addressed, not operational profile adoption.
- Infra selected-observation comparator `28cd65a6246e97ebea50e5665cf1055160dc2245` / tree `2d62a0a5e0ef4ba04fc8cf740ed2e07a0fe34b99` independently SOURCE GO, local/GH/GV exact; 45/45 normal and optimized, plus 12 adversarial optimized cases. Existing schema1 compatibility, exact scope/identity; candidate target UNKNOWN, approved target checks PASS/DRIFT/EXCEPTION only with valid evidence. No install, lock, profile policy, native authority or production change.
- Existing SDK normal/optimized proof receipt `d5060951…` supplements the prior checkpoint; no new run or separate reuse framework implied.

Next F2 task: complete authorized host census and source observations for actual selected runtime. Actual producer T009 OPEN; Beelink reconnect pending, Air/Windows offline. Preserve candidate/approved/runtime distinction and existing T003/T004 decisions. No F0–F6 gate or native task closure; public main and runtime unchanged.

## 31.12 — Mini-first F2 evidence and owner sequence (append-only)

- Owner directed Mac mini first, Beelink/MacBook deferred. F0/F1 source evidence accepted at scope, not programme closure. Version matrix lives in existing [Infra baseline/policy source](https://github.com/arvectum2/arvectum-infrastructure/tree/3176fefe85c5a395c909f0b510e6e767b758f1ce), observation evidence in [Infra producer R2](https://github.com/arvectum2/arvectum-infrastructure/tree/677fc039d59d1bf4b4aa3006f8207043e5d3e548). No parallel matrix/registry.
- Owner-approved exact five CLI lock targets Deno2.9.10, jaq3.3.0, rustic0.12.1, zellij0.46.2, bottom0.16.1: source commit `3176fefe85c5a395c909f0b510e6e767b758f1ce`/tree `34352af0978eeee7b3aaee46686cefa7b064d237` independent GO, 20/20 actual read-only check rc0 (old source15/5); no reinstall/downgrade/runtime binary change. Exact artifacts/rollback T004/T005 HOLD. Infra main unchanged. AEU scoped targets not approved, separate from CLI lock.
- Historical producer R1 `518e89` 51 scopes/44 observed/7 unknown, independent receipt integrity and six mapped processes corroborated; F01 source HOLD corrected in R2 `677fc039d59d1bf4b4aa3006f8207043e5d3e548`/tree `3f7c94fdee1bf1144c864163b6415a43579f343a`, exact GH/GV, 12/12 targeted plus prior 40 toolchain/45 comparator normal/-O. Actual R2 receipt `ff85dc…`, private evidence `c4b1de…`, comparison `b4cb6f…` independently GO: 57 scopes/44 observed/13 unknown; seven selected UNKNOWN because mapped descriptor exact version unproven, named installed ARC26.15.0/TA-AMC-DP-AWM3.15.3/SIBUR3.12.14 not conflated with running executable. PG/AV/daemon selected identity unknown; all57 AEU comparisons UNKNOWN because scoped targets not approved.
- Actual bounded AWM census36/36 loaded associated CP3.15.3 (18 exact,15 versioned alias,3 generic), three dormant including old3.14.11 untouched. No five CLI refs within sampled1463 backup/AV source; Apple ssh/rsync separate, Restic0.20, Homebrew/Desktop Docker same version but distinct digest, ClamAV image1.4.7. AMC+Company and OS persistent/operator/observer CP3.15.3 sampled. Loaded WSF07A CP3.14.11, last1, policy expired17Dec, installed retained release differs current; not diagnosed as Python error. Original contract mandates3.14, CP315 successor docs `30b3fbe` plus22+22 synthetic PASS only; no mandate renewal/extension or runtime switch.
- TA native/DTR CP315.3; optional EIS browser helper3.12.14 (only1/4 exact dependencies available in current CP315 env, three missing; official frozen lock metadata compatible, isolated artifact qualification underway). SIBUR archive UV3.12.14 with nested MI3.14.11: 12/19 exact deps verified, seven missing, six official compatible lock candidates, pydantic-core2.46.5 CP315 ARM wheel unavailable. Import/fixture tests not environment closure. TA SDK/SQLAlchemy/psycopg differences, exact env and DB-binding not established; native41d24 vs old Docker89d4 separate. ARC isolated Node26.15.0 vs host26.15.1; live change blocked by exact runtime/source drift (105 scope:20 exact,23 differ,62 absent), no automatic upgrade. ARP qualified trusted CP3.12.16 remains intentional exception.

Next: exact Mini scope decisions (AEU T003/T004), staged dependency/artifact qualification and existing T009 observations, selected version proof or explicit exception; no in-place upgrades. Other devices only when owner resumes and actual access available. Full F2 (and F0–F6) remains OPEN; no production/runtime/main change.

## 31.12 — Mini isolated compatibility checkpoint (append-only)

- ARC Node qualification private receipt `c7371c8…`: exact copied six fixture/module files, old26.15.0 and candidate26.15.1 each 38/38; each paired selector draft changes one literal, bash syntax and preimages checked. No service change. Actual F3 source authority HOLD: live-gateway/owner-auth/gateway-contract absent from scoped local Git objects, 105 main comparison paths 20 exact/23 differ/62 absent. Reconcile exact live source/release and authority before any native selector switch; fixture proof is not live release acceptance.
- EIS inactive CP315.3 helper package `WHEELS875ab3af…`, qualification `0a05294a…`, inventory `5ab4b932…`: independently GO in isolated package scope, four exact lock wheels (three official downloads, one local), 10/10 normal and optimized, pip check, 1,815 entries; no active change. Single isolated headless Chrome159 fixture receipt `9c2333a0db94986a73d02525e48f5394c5a95b929260e45e3827cbd72ae85d95` HOLD: Chrome exit21 failed socket/profile directory. Network denied, Chromium sandbox enabled, no provider request/bypass/retry/live rebind. Exact next compatibility action: diagnose isolated profile/socket/custody and seek fresh scoped fixture approval if needed, not a second automatic run.
- SIBUR hard pydantic-core CP315 wheel gap remains; no substitute pair or in-place change, distinct qualification needed. Mini-first owner sequence, previous CLI20/20 source-check and R2 census remain unchanged; Beelink/MacBook deferred.

Next: reconcile ARC F3 canonical source and independently resolve isolated EIS runtime compatibility within existing producer/consumer gates. No F0–F6 gate or native task closure, no actual service rollout or source main change.

## 31.12 — F3 Company ordinary source reconciliation (append-only)

- Actual GH/GV Company main `df4b60eaf085707c58b00c838c4e19240d6069c9`, local main `5a241ab58435698a59957a9dfdc3889e646724c5`, common `cf2a8f7ce3d099961113139ece3885738cc2e6ac`. Unique commits 20 public/82 local (11/73 nonmerge, 9/9 merge). Stable patch-ID match only 1 (local69961116/public9f6b12f4); from common base changed 106 public/128 local paths, 87 overlap of which 73 identical final blobs and 14 different. Neither ancestry divergence nor one patch-ID is an instruction to replay changes; preserve both histories and dirty occupied governance checkout (three entries).
- AEC draft `387b68694e875457eef94225b9bc357ae361aafd` not ancestor of public main. Scoped 89 draft tracked AEC-related paths: 19 present in public (5 exact,14 modified),70 absent. Public already includes inventory/private_output, CI shadow/declared versions and SDK surface/comparator, recovery/metadata tools. Reuse these existing slices; don't bulk import old PR47, absent source does not imply missing actual capability. No executable or private output changes in this branch.
- From the exact audited Spec004 branch `c672f9a96558a8389cdfd9eea0bf43811d879c89` (descendant of public main): incorporate only 3 exact [AMC003](../003-amc-procurement-search-ux/spec.md) design blobs from `f3ac6e1d61fdb2780561d5df73f3d03c966fdd2a` and its three documentation-only append sections (owner view, product roadmap, strategic roadmap), preserving every existing prefix. All AMC003 tasks OPEN; separate historical 003 CRM branch not touched.
- Private/local source lanes are distinct: 23 review identities in audited crosswalk, 8 governed PORT; existing 35/43 single watcher and 5 OS delegated paths. Local registry raw, private canonical board/read proofs, native receipt/owner metadata, source locators and runtime artifacts not copied. Public MC-PROJECT-SOURCE-SUPPLEMENTS identical to local at reviewed heads, no needless rewrite. No new project/source registry or board; current acceptance remains per MC-T001/T010–T021.
- AMC executable candidate `7fd0b0fb54a44b17d6e2a04ff8ea37748f6f13d5` separate descendant of public main, 38 commits. Actual V7 installed manifest `6484ed53…`/independent receipt `9be19b86…` remains a separate operational evidence pin, not main parity. Source-only analysis summary `e6450c0…` not deployed. AMC executable lane independently reconciles exact source and installed provenance; no importing local divergent executable tree here.

Next F3: independently review this narrow ordinary docs integration, combine with the exact verified AMC executable source only when disjoint or explicitly reconciled, keep private/native evidence private. No automatic main merge, cleanup, force-push, or runtime switch. AEC/MC/AMC003/Spec004 formal gates unchanged; all F0–F6 OPEN.

## 31.12 — F3/F4 source checkpoint (17:10 UTC; append-only)

Evidence is per owning repository. All F0–F6 remain OPEN; source merge, source-only GO, static qualification and actual operation are different states. Existing acceptance and native task markers are unchanged.

| Slice | Verified status and exact evidence | Next eligible action / HOLD |
|---|---|---|
| F3 Company / AMC | **SOURCE MERGED:** [Company main `d40610555a05d8e3ff603967070cb86b82df4b05`](https://github.com/arvectum2/arvectum-company/tree/d40610555a05d8e3ff603967070cb86b82df4b05), tree `2ec616a84816a0cae2192726368bd95464f5eb80`, GH/GV exact. Combined `5d8fc201` preserves `7fd0b0f` executable bytes, append-only planning docs; independent 22/22 CP315 normal and optimized. Divergent local main/dirty work retained. Actual V7 remains separate and unchanged (manifest `6484ed53…`, receipt `9be19b86…`); new analysis-summary source is not deployed. | Exact native startup/registration, protected config and WON scope, DB/TA/ARC readiness, historical callback/metadata and rollback, then separately admitted single release and actual owner readback. No source merge implies runtime promotion. |
| F3 Infra | **SOURCE MERGED:** [PR7 / main `17b96f283a0f0679e7b1b27cce58eb51a1437540`](https://github.com/arvectum2/arvectum-infrastructure/pull/7), tree `570f40cab9d4dddbf2b20e6beef9df8c50148d73` GH/GV exact. Prior Mini R2 census 57 scopes (44 observed, 13 unknown), all57 candidate comparisons UNKNOWN. Further disk/source candidate `c91df9e174d40388950a9cd4e5b854b1db9706d2` independent source GO only. | Continue selected-runtime proof/explicit exceptions and exact qualification in Infra. Native Docker cancellation and paired activation HOLD; no tool install or approved AEU profile inferred. Other devices remain deferred. |
| F3 TA | **SOURCE MERGED / MIRRORED (17:27 UTC):** [PR829](https://github.com/arvectum2/tender-agent/pull/829) merged `28b1062ccc1bed6dbe7f4ef0413157a9a925b128`, tree `eb23eeb6e2783e5aa270e56ff5905077cf4301d2`, parents `dfa65110` and independently accepted head `5330b8bee49d2ae51b63ae8d6ae6a8aa480eef19`; all11 hosted checks SUCCESS, four ordinary source histories preserved, spec criterion-link and deterministic test deadline corrections only. 45/45 isolated DTR tests CP315/CP312. GH/GV main exact `28b1062…`, 159/159 remote refs parity confirmed; no local main/dirty checkout mutation. | Preserve dirty feature/private native history; separately qualify native source rebind, existing schema133/SDK/DB roles and fresh ARC/TA readiness. Native active source remains `41d24ddf…`, old Docker separate; no provider, new DB or replay. |
| F3 AWM (P0) | **SOURCE GO / MAIN HOLD:** `bcf40545c20705c48ab5721c65b3c1eec6c83105`/tree `966fd13accb11158630e62efeb1f9e5dc1eb16e3`, main `f755fba`. Integrated offline evidence, four test import fixes; seven loaded jobs use mutable canonical checkout. | Missing historical scope/evidence (`scope.bin`) and remaining main gate; protect active jobs and wait for Jan 1 natural backup/AV receipts as admitted. No main or runtime switch merely for source parity. Contractual P0 continues. |
| F3 ARC / OS | **HOLD:** ARC 34/34 historical deployed pins receipt `e30603276f215e85388152fbcb6ccafb0c24ac2d038ba9a9d9f1574e924f0b8d`; six exact files differ from newer source, keep newer main. Node26.15.1 static closure SHA `1ac6dc27546aaa7d1adb5b1569e7cc22dbc112cc2665b1ebb5510fb1abbc5ee1` (64 physical ARM64/71 aliases). OS WSF-07A successor proposal `30b3fbe`; old policy expired, no renewed authority. | ARC dynamic/native exact release independent admission and WSF-07A successor review/renewal separate; no selector swap, collector replay or grant change. |
| F4 TA / DP / AMC | **INDEPENDENT SOURCE GO (17:25 UTC update):** TA admitted-ID finite query `6110422476cbd3776465b103b84a79cde3d0d9d9` and authenticated service `5664bf43ac503f887643221014dc3a14da687757`; DP structured-generation page integrity `c5024bfdb224f9b19cb185907b4f112bd1a37617` / tree `05708dc99d1f0cb5206b831a8c23ff1809a39262` (43/43 CP315 normal/-O); AMC corrected query readside `41a387b6c5c973dbe2ee97f1461a0a6ceda8c61a` / tree `d8f330a0dff8179c3c66331568bbe8031da9c4e4`. Actual TA SQL/auth implementation and AMC wire exercised in isolated two-tenant synthetic fixtures: 8/8, no live data. Existing TA013/014, DP001 and AMC003 only; DP document manifest not market coverage. | Integrate exact ordinary source in owning repos; qualify canonical source/identity and tenant ACL with actual admitted evidence, typed query/native role binding, source coverage and official link/status/cursor only where producer supplies them. No corpus-wide or live authority promotion from synthetic fixtures; no fabricated field, duplicate registry/crawler or separate database. Actual coverage, native query, ordinary-chat E2E and product acceptance remain OPEN. |

Continue F3 per eligible lane while F4 is bounded to independently testable source slices; downstream rollout remains gated by the actual producer/consumer contracts. No programme phase, operational acceptance, source authority, provider permissions, grants or business decisions are changed by this dated note.

## 31.12 — F4 owning-source merges verified (18:05 UTC; append-only)

All three owning repository main heads below were independently read from GitHub
and GitVerse and fetched as exact local Git objects; these are **completed
source integration**, not native admission. Prior F3/F4 evidence and every
formal gate (F0–F6), AMC-003 task and native producer acceptance remain unchanged.

| F4 owning source | Completed source evidence | Runtime / remaining gate |
|---|---|---|
| Company / AMC | [PR104](https://github.com/arvectum2/arvectum-company/pull/104) main `c2270e44cc0a22a75b9192f19772b3ec7c6924a8`, tree `3acca5179a40a740297c165228a82a54442f0835`; accepted `41a387b6c5c973dbe2ee97f1461a0a6ceda8c61a` is ancestor. Existing optional GET search, typed finite projection and synthetic browser/contract tests only. | AMC V7 remains a separate admitted runtime. No real tenant query or fresh native AMC search proven by this merge; complete T01/T03/T04 upstream contract evidence, T08 independent actual user path and T09 exact paired deployment/rollback. |
| Tender Agent | [PR830](https://github.com/arvectum2/tender-agent/pull/830) main `38bc719a6e799a64859eb8f9d06f1527cc7e1d9f`, tree `5c975e85ae969fbd23793b6fe9b161cf3a2f3d41`; accepted query `6110422476cbd3776465b103b84a79cde3d0d9d9` and service `5664bf43ac503f887643221014dc3a14da687757` both ancestors. | Existing native TA release is separate; qualify exact native source, runtime/DB-role/tenant binding and rollback. Actual authorized query uses only admitted IDs and finite coverage; absent results do not prove market-wide absence. |
| Data Platform | [PR156](https://github.com/arvectum2/data-platform/pull/156) main `258ec05f6b67494846082ef804c730d0069c9775`, tree `05708dc99d1f0cb5206b831a8c23ff1809a39262`, exact accepted source tree of `c5024bfdb224f9b19cb185907b4f112bd1a37617`. | Native TA's previously observed DP SDK0.4.1 lacks the SDK0.5 structured export operations. Qualify actual coherent producer + SDK0.5 consumer artifact/ACL and return verified document-generation receipts; no new market-coverage semantics. Existing DP WAL/source-health HOLD remains unresolved and is not repaired or waived by a source merge. |

Next in existing F4 sequence: (1) preserve exact native TA/DP source, release,
SDK0.5 and DB-role/ACL preimages; qualify the existing manifest/batch API and
actual tenant-scoped TA read contract, with independent tests and rollback;
(2) only after exact native admission, bind AMC search to that same authorized
readside and prove a real tenant-scoped search with Arvectum, Sionika and an
unauthorized/isolated scope, source receipts, missing/unknown and no private
registry mutation or provider side effects; (3) independently verify actual
owner search/ordinary-chat access, readback, prior V7 parity and recoverability.
Keep DP recovery/WAL HOLD and AWM P0 parallel, without replay or fabricated
data. Full canonical-source, coverage, live tenant, document/cursor/facet and
operational F4 evidence still OPEN. Do not infer F4 acceptance from three
source merges or synthetic tests.

## 31.12 — F4 native preparation checkpoint (18:25 UTC; append-only)

Exact ordinary source candidates (local Git object identities verified, not
main merge or runtime acceptance):

- TA integration `4e0ed838a221ed22f0c96b3121cd89c775f873e5` / tree
  `582a1ca11f5166a57d37a6f77b668eeb8275ef78`: incorporates independently
  reviewed singleton intake R3 `445193a2` and generalized schema133 release
  binding `4b254469`. Bounded existing canonical lookup/create-once logic
  preserves source identity, authority, unknowns and immutable historical
  receipt checks. The actual archived case is not admitted, no real UUID or
  grant inferred, no DB write; native rebind and genuine read/transaction
  evidence remain OPEN.
- AMC admitted-search port `3af1910fc9c57d2033fa303c3c72f556b46346d6` /
  tree `0067da03f705f94eed0ce42d38799ff73f855691`: inactive canonical
  read adapter through existing owner-service composition. Actual upstream
  scope/identity, native tenant ACL and real ordinary owner query remain OPEN.
- DP legacy-native compatibility R2 `7a7701ecd429bb68d9124e23c19d78931a221a97` /
  tree `5a7597b33ad90975a7972d1b6a19b9b6be59ce67`: isolated qualification
  only, actual PostgreSQL compatibility and DP WAL/source-health HOLD remain;
  cannot infer current DP API/SDK adoption or coverage from source.
- Separate AMC V8 dated DTR shortlist filtering `6254d5d20b0bb6cc5cb143d42301ab750afe74ad` /
  tree `fb1e63f14cd46b1f9624a720a9e9309e4e04b8d2`: verified inactive
  package, owner decision pending. Finite verified historical archive only,
  not new source acquisition, full market coverage or canonical search.
  V7 remains the admitted runtime until exact separate activation and readback.

Next: retain all current P0 backup/recovery and WAL holds; finish exact TA/DP
inactive/native compatibility, source/binding/prewrite and ACL qualification.
Authorize only the precise reviewed archived source and canonical lookup,
resolve ambiguity/missing via the separately approved create-once service
if needed, then bind the actual native AMC port and prove tenant isolation
plus real owner GET/readback; no guessed ID, no direct SQL or a fabricated
grant. V8 dated shortlist improvement is an independent owner decision and
must not substitute for the canonical F4 search. Every F0–F6/AMC-003 formal
gate remains OPEN; no source-only result authorizes rollout.

## 31.12 — AMC V8 dated shortlist actual acceptance (20:30 UTC; append-only)

The separate approved V8 operator filter deployment succeeded at 20:29:49 UTC
(23:29:49 MSK) from exact source `6254d5d20b0bb6cc5cb143d42301ab750afe74ad`;
independent actual readback GO. Private activation receipt digest `50488e03…`;
prior V7 preserved. Actual owner root and known filtered GETs 200, 3/3 existing
dated rows and exact combined filter 1/3, explicit dated-only (not market-wide)
scope, 23 project anchors, Sionika/AWM and registry retained; malformed filter
400 and direct unauthorized filter 403. Metadata job unchanged. No provider,
source scope, DB, TA or DP deployment occurred in that operation.

This closes only the separately approved V8 dated-table publication. All
F0–F6 and AMC-003 formal gates remain OPEN; no new coverage, current market
status, actual admitted canonical UUIDs, native tenant binding or full-market
search is inferred. The accepted AMC port remains inactive. Next: exact
TA canonical source/tenant binding and DP producer/SDK compatibility, then
actual AMC admitted search/independent readback; DP WAL HOLD persists.

## 01.01.2027 — F4 native catalog execution checkpoint (12:32 UTC; append-only)

All F0–F6 and AMC-003 formal gates remain OPEN. Preserve the single DP
producer / TA subject-logic-and-canonical-catalog / AMC search interface;
do not create another market database, crawler, tenant registry or dispatch
path. Owner participation registry and V8 dated archive filtering remain
distinct from actual admitted market search.

| Slice | Evidence now | Next executable dependency |
|---|---|---|
| TA /3 source successor | [PR833](https://github.com/arvectum2/tender-agent/pull/833) exact new head `ab378d5a3e5a6814553355ec373f3426a559a91d`, tree `50cdfc22d360a79f4e9ee370162ceffac50c0d36`, local/GitHub/GitVerse branch parity. Parent `b07823681ae053f050de6cf1dafb318440a843ad`; prior hosted quality job failed only at the pre-existing SOAP ZIP fixture dedup test (10,236 passed); the fixture created identical XML entries with differing wall-clock ZIP timestamps. New commit changes only the fixture helper + regression test, preserves caller-supplied special ZIP metadata and compression. Independent SOURCE GO; CP315.3 focused projection/catalog/collector 89/89 PASS. Fresh [CI run 53138468779](https://github.com/arvectum2/tender-agent/actions/runs/53138468779) still pending; no main merge or runtime activation. | Wait for exact hosted CI and applicable main-merge admission. Re-pin the previously prepared /3 inert stage (it pins old `b0782368`/tree `b1f0eee8`; do not replay it). Materialize only the accepted new source with exact source/venv/SDK manifests, independently qualify and review the /2+/3 binding, preserve actual V8/TA/ARC readiness, recoverable preimages and rollback. Only then obtain exact separate native release admission. |
| Existing TA SaaS authorization and channel | Current source `src/main.py` installs `src/shared/api/router_registry.py`, which already includes `saas_foundation_router`. `/api/saas/me` exists in source; the existing `saas_foundation_enabled` gate can itself return 404. Previously observed native 404 does not prove the route absent, source registration missing or the actual setting's value. `src/tender_research/catalog_channel.py` is an independently tested but unmounted factory for `POST /catalog/admitted-read`; `admitted_catalog_service.py` rechecks current tenant identity/legal/role and server-controlled source scope before/after query. | On the exact qualified *isolated* release, separately validate existing SaaS feature setting and typed route using isolated non-live identities with the existing role/legal boundary, disabled/unauthenticated cases and no default public catalog mount. Before native enablement prove the actual authorized tenant/member/customer-to-organization/actor and canonical source-grant/row UUID binding, existing credentials/session (never copied from an unrelated old Pilot or into model context), transport scope and read-only operation; no guessed mapping or new grant from the evidence. Obtain native activation admission. |
| DP source and PostgreSQL | [PR156](https://github.com/arvectum2/data-platform/pull/156) merged main `258ec05f6b67494846082ef804c730d0069c9775`, tree `05708dc99d1f0cb5206b831a8c23ff1809a39262`. Latest inactive source/wheel fixture qualification digest `ddcc32950949a830c05a723ce04dfedf2020fcf65e70e97ebc906a5854bff2da`, 46/46 focused per normal and optimized, CP315.3, PostgreSQL excluded, zero production/provider calls. Earlier legacy compatibility candidate `7a7701ecd429bb68d9124e23c19d78931a221a97` / tree `5a7597b33ad90975a7972d1b6a19b9b6be59ce67` differs from merged source; prior disposable PG trial stopped at isolation preflight, before connecting to test DB. Corrected old fixture digest `260fee79d68af585dc18a047f08a5940fa0e0cff0f63a48e9a2e52002b7382de` remains inactive (default bridge not hard no-egress). Cached PG candidate Linux ARM64 image `sha256:c590d733b2786aaecaaca441f28fc3d60c94b97c4faf9b0d2e80c2464b44f612` verified by read-only image metadata, but a cached, locked Linux CP315.3 DP runner/dependencies are unproved; host CP315.3 is not Linux proof. **HOLD_LINUX_CP315_DEPENDENCIES_UNVERIFIED.** | Pin exact intended DP source, SDK/wheels and compatible Linux CP315.3 runner/driver from already approved local artifacts; no pulls or network acquisition for this proof. Independently review a single disposable `--network none` trial in a verified isolated loopback namespace, no host ports or persistent DB mounts; fresh empty fixture, exact version and no external routes, two exact 32 structured + 10 billing cases (42 per mode), identity-scoped teardown and receipts. Until the runner/dependencies and hard isolation are proved, do not run old bridge recipe or imply PostgreSQL acceptance. DP WAL/source-health/native producer admission remain separate HOLD. |

After the source/release dependencies and *actual* authorized TA source scope
exist, bind the accepted AMC port to that same server channel, read an existing
admitted real record and re-read with actual current tenant identity, verify
scope drift/foreign access rejection and AMC source/date/region/method/filter
displays only where supported by the producer. Current passive archive is only
4/16 verified cells, 1,112 verified 44-FZ editions / 1,097 unique procedures,
200 pending documents excluded and 11 cells missing; neither absence in this
slice nor the V8 finite dated table establishes current market coverage.
Sionika/Arvectum profiles must filter one shared catalog, not become source
ACLs. No new acquisition, import, direct SQL, credentials, grants or native
changes happened in this checkpoint.

## 01.01.2027 — source continuity nonconformance and actual recovery checkpoint (18:22 MSK)

Owner-directed correction: apply existing EC-R04/R08/R09 before each future
installation/cutover, not a separate programme or gate. V8/TA source recovery
exposed that some historical source/materialization and rollback inputs lived
only in local deployment artifacts rather than the owning Git history. Treat
this as source-continuity nonconformance, not as an operational outage or a
new permission. Recover exact portable source separately, preserve divergent
local branches, pin the admitted artifact and reproducible rollback, keep
secrets/deployment values/private receipts external; confirm local Git and
the existing GitHub/GitVerse refs before an installation. No raw private
publishing, reset/rebase/force, new authority or automatic release.

- **AWM actual narrow recovery:** draft [PR88](https://github.com/arvectum2/arvectum-web-maintenance/pull/88), exact accepted docs `06aec742671ff5f5bee3ff5ccf1cd9c0335b60d0`, local/GH/GV parity. MRC one isolated SQL-only import ACTUAL LOGICAL DB PASS; job exited 0 at 16:56:19 MSK after 21 tables, 8,822 rows, 21 checks, 44,119,076 raw SQL bytes; import 65.289 s/total 73.971 s. Durable pre-cleanup DB receipt `63a0db5fcb6cb5cc6bf7e6215dbf376ad6807b1b182d5fe7884afb29bd0daa14` (cleanup NOT_VERIFIED at creation), separate terminal `38a56cd86d925d83bf5f15b109d923587ac5027df561633315a89d0ba57e2b2a` cleanup PASS (container removed). Independent readback: native/seed/CURRENT unchanged; private temporary evidence retained. No provider contact, new file restore, functional HTTP, contractual RPO/RTO, retention or production activation. Do not repeat successful SQL-only proof; next existing AWM recovery gate is a profile-driven isolated CMS/application smoke engine qualified for compatible CMS/PHP/DB and exact read-only source, then separately admitted scope; natural KCSON/GMZ and MRC selected transport remain separate.
- **F4 inactive TA release:** candidate `ab378d5a3e5a6814553355ec373f3426a559a91d` / tree `50cdfc22d360a79f4e9ee370162ceffac50c0d36`, actual isolated stage receipt `7f72f0d6d0519f1029da8bff408472a45093b4aabc3cbac93e96e3ed2f66e763`, qualification 19+19 PASS (facts `723a58a28c6dbb41ae6be55470569c4442deccddfd772311c117f4e432ef4565`, qualification `1cf50e10ffd976a407442fa15b4ff0667f1c8d690c1ebfcd30f395e8ba7ea38a`). TA portable partial source recovery `d958c88d1ef790cb54993729058da02e302a1e5e` both mirrors. AMC historical source parent `6254d5d20b0bb6cc5cb143d42301ab750afe74ad`; separate portable source recovery `f4/amc-v8-portable-source` at `95fa7372146ef3a1aea06bdec84cd69abd735d47` / tree `19afe2e3c781305abf2d4f7804b1b1fc43482b69` independent SOURCE/PRIVACY GO for isolated branch publication only; native publication rc0 at 18:23:04 MSK, exact local/GitHub/GitVerse readback, both remote main refs unchanged `d843b884660f4396aa473a5b8e91e842d755d290`. 53 logical roles / 47 unique templates, no private deployment values committed; not a runnable successor. ARC offline pure helper was redundant to existing /3 and not integrated.
- **Next F4 visible milestone:** the existing native installer only admits initial migration; supported source-only release switch preserving historical DB receipt is absent. Complete source-controlled exact native successor release/rollback mechanism within existing authority, separately qualify and admit the actual switch and same-tenant TA/ARC authority; then bind AMC to the admitted canonical catalog and verify actual owner search/readback. No re-run of the 19+19 stage proof absent drift, no re-migration/rights changes, no private data copied; no live provider/DB/rights changes occurred. The inactive stage and portable archives are not evidence that live canonical catalog is displayed in AMC, that DP has passed its runtime gate or that search covers the market.

All F0–F6 / AMC-003 formal gates and unproved AWM product gates remain OPEN.
Product repositories and existing private evidence own the detailed records;
this crosswalk is not a second task registry.

## 01.01.2027 — shared source and Mini toolchain checkpoint (22:10 MSK; append-only)

The following exact ordinary PR merges were re-read from their owning repositories. These are bounded increments to existing tasks, not new task IDs, phase closures or a declaration of runtime parity.

| Existing phase | Actual completed increment | Remaining gate |
|---|---|---|
| F1 — module reuse | AWM [PR89](https://github.com/arvectum2/arvectum-web-maintenance/pull/89) `b37f5a97f2e628e0dc8438a6e67ff563f2f2d0ec`: common overview predicates, net −30 production source lines. Company [PR109](https://github.com/arvectum2/arvectum-company/pull/109) `3bddef849cf3951605471899a3095fa0a80710f4`: strict label/count predicates; [PR111](https://github.com/arvectum2/arvectum-company/pull/111) `3b417053fe35a604dd72baa3bf281b400195d3bf`: three identical canonical JSON serializers consolidated into an existing module. Both preserve unknown versus zero. DP [PR157](https://github.com/arvectum2/data-platform/pull/157) `9d265b40b32f7ec2333843624bc7f06f971be8ab`: shared SDK document multipart metadata, existing wire contract unchanged. Infra [PR11](https://github.com/arvectum2/arvectum-infrastructure/pull/11) `cab98d495e19f9b8e3cf59b1b469337cbb906175`: shared audit report renderer and dated upstream release discovery. | PARTIAL / OPEN: independently reviewed narrow source reuse, not all modules or deployed consumers; keep domain-specific logic separate. |
| F2 — development tooling | AWM [PR90](https://github.com/arvectum2/arvectum-web-maintenance/pull/90) `44a027151c051baf81114a885d335f2fb1d0b1c4` and [PR91](https://github.com/arvectum2/arvectum-web-maintenance/pull/91) `9cc40c86bbdb95b276f65143573f7db1f7e47576`: common Ruff 0.17.8 and CP3.15.3 developer pin, focused lint cleanup. Company [PR110](https://github.com/arvectum2/arvectum-company/pull/110) `fcd58f06c1d0745151e4365d53fd3f044a28c363`: same Ruff version/rules, compatible py311 target. DP [PR158](https://github.com/arvectum2/data-platform/pull/158) `20a5feea7c8b1eef4219b928b5e566159fd986c5` and TA [PR834](https://github.com/arvectum2/tender-agent/pull/834) `4f46d25f5ccb9592ac4eca47916d1424d73c87f4`: development Ruff-only locks, identical 18 artifact hashes, no unrelated dependency upgrade. | PARTIAL / OPEN: no CI matrix or deployed Python floor changed, no package installation implied by developer declarations. |
| F2 — actual selected Mini tooling | Infra [PR12](https://github.com/arvectum2/arvectum-infrastructure/pull/12) `48ec305a17aab71929c1f492945b87338e0f1298`: sole CLI lock change xh 0.26.3→0.26.4 after qualified, selected-binary readback; previous keg and recoverable copy retained. Independent observations uv 0.14.0 / Docker CLI 29.10.2 reflected in candidate profiles. Infra [PR13](https://github.com/arvectum2/arvectum-infrastructure/pull/13) `25c20bcb2e632258ba4f1fde0fed500255d8cb70`: selected Homebrew Git 2.98.0 / Node 26.15.1 already matched dated targets, candidate profile versions reconciled. | PARTIAL / OPEN: actual selected version does not promote candidate AEU profiles or prove every service uses the same binary. Docker CLI observation is not daemon/engine runtime proof; Node observation is not live ARC runtime migration. Other machines deferred per owner. |
| F3 — active releases | Source merges above are not native releases. AWM combined owner-report preparation (monthly reporting, recovery details, contractual calendar) is separate from the reviewed merges; installation pending, not observed on the active portal. Existing [AWM PR88](https://github.com/arvectum2/arvectum-web-maintenance/pull/88) remains open. Prior SQL-only recovery proof remains valid within its scope. | PARTIAL / OPEN: exact accepted active-package identity, admission and rollback; AWM-020/080 next functional recovery block remains a profile-driven isolated CMS/application smoke engine, extending prior file/SQL evidence rather than repeating the SQL-only import. KCSON/GMZ natural cycles, MRC selected transport and DIPI missing source files remain separate. |
| F4 — canonical procurement search | TA stage and source-recovery evidence from the previous checkpoint retained; TA834 and DP157–158 are development/source maintenance only. | PARTIAL / OPEN: native TA successor binding, actual authorized same-tenant catalog/ARC and AMC readback, and DP isolated Linux CP315 dependencies/PostgreSQL qualification and WAL/source-health remain distinct outstanding gates. No stage replay without drift; no live catalog, market coverage, ordinary-chat AC17 or DP runtime acceptance inferred. |

Continue the existing Spec004 order and product scopes: prioritize AWM pending operational package and recovery, then the bounded F3/F4 producer-consumer path; parallel source-only F1/F2 reuse is not a substitute for those deliverables. Existing native admissions, rollback evidence, customer obligations and authority are unchanged. All F0–F6 / AMC-003 formal gates and unproved AWM product gates remain OPEN.
