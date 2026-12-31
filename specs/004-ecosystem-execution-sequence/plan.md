# Plan — 004 / последовательность выполнения

Scope/acceptance: [spec](spec.md); [execution map](tasks.md). Baseline audit `d7f7899b`.

## Граф

```text
P0 obligations and existing incident handling continue throughout.
F0 source authority + provenance
  ├─ F1 reusable module behavior audit (read-only and local fixtures)
  └─ F2 infra toolchain/profile audit (read-only and local fixtures)
       F1 + F2 joint selection and explicit exception resolutions
          → F3 bounded source/runtime reconciliation
          → F4 TA/DP/AMC corpus/query/ACL
          → F5 named consumers AWM / DealForge / Sionika / OS
          → F6 operational evidence / recovery / paid / retirement
```

Read-only diagnostics F1/F2 may run independently after their exact F0 source is identified; implementation must await relevant prior gates, not wait for unrelated inaccessible projects. Any phase may HOLD on individual slice; unrelated eligible source work continues. Do not convert an unresolved scope into authorization or green. AWM P0 contract/incident work never waits for discretionary portfolio refactor.

## Existing native work (source pinned through audit or referenced branch)

| Lane | Existing authority / reusable work | Integration or guard |
|---|---|---|
| Company | AEC001 draft PR47 (source exact `387b6869`, mirrored branch, not ancestor of public main `df4b60e`), docs reviews and accepted main tools; public main separately has static CI shadow and old DP/Compliance pins, not full draft; Spec001 MC-T001/T010–021; Spec002 watcher; [roadmap](../../docs/roadmap/ROADMAP.md) | Existing derived inventory/CI shadows/source provenance; no second watcher or board; scope reconciliation of accepted slices |
| OS | [traceability 001](https://github.com/arvectum2/arvectum-os/tree/d3cdb8e014f416ad3c969413d6ddbeb3bb72d523/docs/engineering/specs/001-roadmap-traceability), [script-first 002](https://github.com/arvectum2/arvectum-os/tree/d3cdb8e014f416ad3c969413d6ddbeb3bb72d523/docs/engineering/specs/002-script-first) | Neutral contracts/advisory; no domain or grant takeover |
| Infra | `specs/001-infrastructure-roadmap-traceability`, `002-infra-toolchain`, `002-environment-unification` (AEU); PG19 operational docs | Distinct lanes despite two 002 prefixes; versions and exceptions evidence; no competing updater |
| TA | `specs/013-arvectum-multisource-procurement`, `014-sionika-electrical-procurement`, `015-granular-procurement-card`, `016-ta-amc-chat-integration`; 004/005/006 operational evidence | Amend existing corpus architecture candidate `fd3f328`, no new provider/second registry; legacy current data and exact owner states preserved |
| DP | `specs/001-consumer-roadmap-traceability`; passive-corpus alignment `0b2598c` | Existing acquisition/extraction/index; no procurement authority or CRM |
| AMC | Company Spec001/002, candidate [Spec003 search UX](https://github.com/arvectum2/arvectum-company/tree/f3ac6e1d61fdb2780561d5df73f3d03c966fdd2a/specs/003-amc-procurement-search-ux) | Source-only docs candidate; preserve current V7 owner interface/data provenance |
| AWM | `specs/001`–`026`, e.g. 003/004/006/008/009/011/015/016/023/026; [existing AWM integration source](https://github.com/arvectum2/arvectum-web-maintenance/tree/00063d3e219f62d7bc3040679c25f140253acfd7) | Existing exact deployed modules and continuity gates. Contracts/SLA/backup/restore remain product owner facts |
| Others | DealForge S0–8, Sionika Sales SS001–010, ARC/ARP/Skills, individual portfolio triggers | Keep separate; admit named consumer, license and tenant, actual business evidence before rollout |

F0 initial source baseline is dated, not current runtime approval. AEC001 historical markers not promoted. Use current canonical product specs for actual task IDs, CI, independence, protected lifecycle. Additional refs in [audit](../../docs/operations/ECOSYSTEM-PORTFOLIO-AUDIT-2026-12-31.md).

## Slice protocol

1. Select one actual need and responsible product from the current phase; record exact refs and scope, pre-existing equivalent implementation or explicit gap. Reuse first.
2. Characterize both expected behavior and failure modes before modification. Preserve canonical domain, rights, independence, release pin and producer/consumer ownership. Demonstrate benefit against the same scenario; unmeasured metrics remain unknown.
3. Implement in the owning repo, isolated source branch; script-first, no broad changes. Avoid a common package unless real consumers justify it. Run pinned Python 3.15.3 normal/optimized where applicable and actual native-stack tests, negatives, fixture replay, exact diff/CI. Source-only independent GO is not deployment GO.
4. Record acceptance evidence in owning product spec, not a second task ledger. Sync authorized mirrors; no main merge unless exact scope admitted. Preserve rollback/preimage prior to any replacement. For data/production/service/license permissions require separately established authority, then independently verify actual output, no unintended effects, recovery and follow-up.
5. Stop a slice on unknown source/tenant, drift/conflicting authority, failed negative or regression, unavailable decrypt/restore/rollback, native approval denial, no measurable need, altered control/contract. HOLD with exact blocker, preserve work, continue unrelated valid slice. Roll back using exact approved preimage only if safe and separately authorized, never replay blind.

No destructive cleanup, no duplicate copy, no model quota claim without measurement, no live polling or new schedule from this specification. Release and retirement gates are product-specific, not an effect of completing F1/F2.

## 31.12 — owner sequencing for F2

Mac mini is the first staged reference environment. Finish its source/installed/actual selected identity, explicit candidate/approved version matrix, consumer compatibility and exact exception decisions before reproducing justified targets on Beelink and MacBook Air. Owner deferred these other hosts; Windows remains offline. Do not extend scope, activate profile policy or infer a three-host baseline from one device. F0/F1 work accepted to source-only scope and F2 initial source evidence are available; F0–F6 remain OPEN. Existing Infra evidence and spec lanes own the matrix and observation contract, no new registry. Separately owner-approved five CLI lock targets are source-only; artifact/rollback qualification is distinct. AWM P0 continuity still outranks modernization.
