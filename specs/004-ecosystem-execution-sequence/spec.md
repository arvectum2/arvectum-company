# Feature Specification: 004 — последовательная интеграция экосистемы

**Статус:** owner-directed planning candidate, 31.12.2026. Не разрешение на merge, production, изменение данных, прав или договоров.

## Контекст и границы

Цель — провести единый последовательный цикл уточнения источников, проверки повторно используемых компонентов, инфраструктурных профилей и реальных интеграций, не переписывая работающие продукты. Основание: [аудит 31.12](../../docs/operations/ECOSYSTEM-PORTFOLIO-AUDIT-2026-12-31.md), точный baseline `d7f7899b36d670b517dd1e1be1afed1625a84f8b`.

Это управляющее дополнение (crosswalk) к существующему AEC-001, а не новый проектный реестр или параллельный backlog. [AEC-001 draft spec](https://github.com/arvectum2/arvectum-company/blob/387b68694e875457eef94225b9bc357ae361aafd/specs/aec-001-unified-ecosystem/spec.md), [tasks](https://github.com/arvectum2/arvectum-company/blob/387b68694e875457eef94225b9bc357ae361aafd/specs/aec-001-unified-ecosystem/tasks.md), [разбор PR47](../../docs/reviews/AEC-001-PR-DECOMPOSITION-2026-11-22.md). Не объединять весь 91-файловый draft PR47; восстановить существующие принятые срезы и зависимости по фактам Git. Два других Company scope: MC-T001/T010–T021 в [Spec001](../001-mission-control-roadmap-traceability/tasks.md) и watcher [Spec002](../002-owner-project-source-watch/tasks.md); AMC003 существует на `f3ac6e1d61fdb2780561d5df73f3d03c966fdd2a`; исторический независимый 003 Workspace First correspondence/CRM на `968c31d16e5b5df3f4dca27b6f19e77f1ac14515`. Номер 004 не занят: на 31.12 фактические 97 heads GH и GV совпадают; проверены все 97 (70 доступных Git trees, 27 remote-only посредством GitHub directory metadata, из них три без root specs). 004 не переименовывает эти IDs.

[Strategy 2.0](../../docs/business/COMPANY-STRATEGY-v2.0.0.md), [PORT](../../docs/portfolio/PORTFOLIO.md), [AC305](../../docs/portfolio/AC-305-CROSS-PRODUCT-DEPENDENCY-AND-OS-CONTRACT-RECONCILIATION-v1.0.0.md), [continuous execution](../../docs/operations/CONTINUOUS-TASK-EXECUTION.md) имеют приоритет. AWM P0, TA/AMC P1, ARC continuity и DP/OS по доказанному потребителю; исключения для реальных обязательств, а не для ускорения отчёта. 23 AMC review identities не равны восьми governed PORT. Product/source registries остаются владельцами своих данных, AMC показывает сводку и существующие typed owner actions через канонический сервис.

## Требования

- **EC-R01** — При любых действиях сверять exact canonical ref/commit/tree, observed runtime provenance, dirty/untracked и reserved worktree, права/владельца и датированное доказательство. Нельзя принимать cached ref за actual remote, процесс за здоровье или отдельную копию за отдельный продукт.
- **EC-R02** — Сначала инвентаризация и characterization reuse. Сравнивать actual consumer calls, data schema, retries/error semantics, idempotency, clock/freshness, authority, security/tenant boundary и rollback, а не совпадение названия/версии. Reuse existing modules first; один минимальный заменяемый компонент только после двух доказанных real consumers и измеримой пользы либо риска. Не строить новый общий framework.
- **EC-R03** — Infrastructure inventory отдельно от продуктовой логики. Единые профили/версии там, где совместимы, Python 3.15.3 для текущих Python-контуров, исключения (например, доверенный ARP 3.12, PHP/Swift/Kotlin) с владельцем, причиной, квалификацией и сроком пересмотра. Не менять runtime/профили/сеть по одному несовпадению версии. ARC-first; никакого обхода native grants.
- **EC-R04** — До новых функциональных внедрений согласовать расхождения source/runtime/branch/CI; не reset/rebase/force-push чужую работу, не удалять данные и истории. Переносить только узкие принятые изменения с сохраняемым preimage и tested rollback; без owner approval — исходники/фикстуры, а не live switch.
- **EC-R05** — DP acquisition/document extraction/index/provenance и TA procurement authority сохраняются; одна admitted neutral public corpus, restricted sources scoped by tenant; append-only source revisions, official identities/lot alias, native typed method (44/223 facet) и unknown. AMC filters/query/coverage/ACL как readside, typed registry writes только через TA service. Без нового database, duplicate collector, direct SQL writes, automatic deal, fake coverage.
- **EC-R06** — AWM service contracts/lifecycle, DealForge buyer RFQ, Sionika Sales private CRM, OS neutral contracts независимы. TA award не запускает AWM: только явный AWM_PREPARE draft. Повторное использование допускается through exact consumer contract; права, частный tenant и business decision не переносятся автоматически.
- **EC-R07** — Evidence states раздельны: DESIGN, SOURCE, OFFLINE/PILOT, ACTUAL_OPERATIONAL, EXTERNAL_ACCEPTANCE, UNKNOWN/HOLD. Для каждого — исходный источник, revision, coverage, timestamp, verifier, limitations. Formal tasks меняются исключительно в соответствующей product spec через её acceptance gates (включая 11-gate review там, где предусмотрен). Никакого двойного подсчёта.
- **EC-R08** — Реальная эксплуатация, восстановление, SLA, paid acceptance и retirement требуют собственных доказательств, санкционированных scope, восстановимого preimage, owner-accessible recovery и независимой приёмки. Актуальные инциденты и контрактные обязательства нельзя прятать за планом или зелёным тестом.
- **EC-R09** — Сохранять local Git/GitHub/GitVerse там, где репозитории и зеркала предусмотрены. Не создавать новые remote, workflow, daemon, locator/watch/scheduler без отдельного обоснования. Исполнение → тест → исправление → independent acceptance → фиксация → следующий доступный срез, без лишней повторной проверки неизменных фактов.

## Приёмка управляющих переходов

| ID | Проверяемый результат | Gate |
|---|---|---|
| EC-AC00 | 23 AMC labels и 8 PORT сверены; extra/missing/conflict источники явны; exact heads и current runtime evidence либо gap | F0 |
| EC-AC01 | Конкретные module candidates классифицированы exact-copy/semantic/intentional/unknown, по двум real consumers, byte/behavior/authority contracts; либо KEEP/NO_EXTRACT с причиной | F1 |
| EC-AC02 | Профили утилит/версий/сред и exceptions привязаны к реальным consumer и source; inventory distinction declarations/observed/runtime, backup/restore HOLD не скрыты | F2 |
| EC-AC03 | На каждый выбранный source/runtime drift есть точный approved source candidate, safe integration/rollback/negative tests, actual live evidence только после допуска; остальное labelled HOLD с next action | F3 |
| EC-AC04 | Один source/identity/tenant contract TA+DP, AMC query/coverage and typed write route; offline replay/ACL/duplicates/revisions, actual admitted source samples, ordinary-chat E2E отдельно | F4 |
| EC-AC05 | Реальные cross-product consumer contracts проверены по exact scope; no-op/no duplicate и отрицательные сценарии; лишние связи остаются optional/KEEP SEPARATE | F5 |
| EC-AC06 | Independent recoverability, contractual/paid evidence, measurable improvement, owner-accessible restore и retirement triggers без удаления до допуска | F6 |

Это критерии переходов программы, не дополнительные unit tasks. Не закрывать существующие AEC/MC/OS/Product задачи по созданию данного документа.
