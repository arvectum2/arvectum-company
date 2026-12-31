# Tasks — AMC-003 (UI extension, all OPEN)

Никаких checked задач до соответствующего независимого доказательства; upstream TA tasks linked, а не подсчитаны вторично в MC-001.

- [ ] AMC-003-T01 [P0] Зафиксировать matrix фактических source/visibility/fields/identity и API parity; подтвердить upstream TA/DP contract versions. AC01, AC04. Dependencies: TA-013/014/016 + DP existing contracts.
- [ ] AMC-003-T02 [P0] Согласовать compact two-tab mock и пресеты; typed facet/filter/cursor/unknown semantics и UX fixtures. AC02, AC05, AC06. Dependencies: T01 design baseline.
- [ ] AMC-003-T03 [P1 gate, TA-owned] Принять нейтральный canonical corpus read contract с revisions/lot aliases/ACL, source-independent ingestion. AC01, AC03, AC04. Dependencies: T01, actual canonical-corpus gate per TA roadmap; не отдельная реализация здесь.
- [ ] AMC-003-T04 [P2 gate, TA+DP] Принять indexed query/facets + exact ACL and document citation contract, три tenant fixtures, stable cursor, counts. AC02–04, AC08. Dependencies: T03; DP authorized retrieval.
- [ ] AMC-003-T05 [P3] Встроить единый поиск рядом с существующим private register, адаптивные чипы/columns/cards/detail, navigation and restore filter state; mock → typed service. AC01, AC02, AC06. Dependencies: T02, T04 for real data.
- [ ] AMC-003-T06 [P3] Включить штатные org/personal saved presets CRUD/permissions/defaults (Арвектум, Сионика, все доступные) через TA/SaaS, без перезапуска ingestion. AC04, AC05. Dependencies: T02, T04, typed private presets service.
- [ ] AMC-003-T07 [P3] Явное idempotent add/open existing в каноническую карточку; сохранить history, decisions, contracts и AWM explicit handoff. AC05, AC06. Dependencies: T04–T06, TA-016 admission.
- [ ] AMC-003-T08 [P4] Независимые synthetic + actual owner search/filter/facet/document/cursor/ACL proofs, performance sample, responsive; точный комплект отчётов по AC01–08. Dependencies: T05–T07.
- [ ] AMC-003-T09 [P4] Отдельно одобренный coherent production switch и rollback; owner actual readback, V7 + registry/AWM parity, no provider or mutation side effects in search. AC07, AC08. Dependencies: T08, exact owner/independent admission. Не отключать старый V7 до PASS.

## 31.12 — bounded F4 source/fixture increment (OPEN)

[T02/T05 preview and evidence](../../docs/operations/AMC-PROCUREMENT-SEARCH-UI-SOURCE-20261231.md):
separate optional owner GET search and existing private registry, typed finite
TA 611042 projection UI, exact cross-contract synthetic probe, filter and
responsive loopback browser fixtures. No default native search port, no
provider or DB, no status/official link/preset/cursor claims, no runtime or
task closure. Actual upstream authority T01/T03/T04 and independent/native
acceptance T08/T09 remain necessary.
