# Tasks — Mission Control traceability candidate

All tasks remain open. Checked means verified, not merely implemented. Cancelled/superseded items stay visible in the ledger.

- [ ] MC-T001 [inventory] Сверить все проекты, архивы, чаты и источники; явно перечислить неизвестные. Requirements: MC-R001, MC-R009. Dependencies: none.
- [ ] MC-T002 [inventory] Зафиксировать независимые исходные списки требований/задач и версий для всех проектов. Requirements: MC-R002, MC-R003, MC-R004. Dependencies: MC-T001.
- [ ] MC-T003 [briefs] Закончить управленческие дорожные карты со ссылками на спецификации. Requirements: MC-R002, MC-R007. Dependencies: MC-T001.
- [ ] MC-T004 [controls] Связать evidence и approvals с существующими регистрами AC-401/402/403/404. Requirements: MC-R005, MC-R008. Dependencies: MC-T002.
- [ ] MC-T005 [controls] Проверить нативные пакеты, legacy adapters и миграцию без потерь; внедрить coverage gate. Requirements: MC-R004, MC-R006, MC-R009. Dependencies: MC-T002.
- [ ] MC-T006 [queues] Сформировать очереди разрешённой работы, owner action, external waiting, held. Requirements: MC-R003, MC-R007, MC-R008. Dependencies: MC-T003, MC-T004.
- [ ] MC-T007 [projection] Подготовить derived projection; допустить через применимый WSF-05 boundary. Requirements: MC-R001, MC-R005, MC-R007. Dependencies: MC-T005, MC-T006.
- [ ] MC-T008 [cadence] Подключить сверку событий и регулярные AC-407 checkpoints. Requirements: MC-R006, MC-R010. Dependencies: MC-T007.
- [ ] MC-T009 [cadence] Проверить целостность на реальной ежедневной работе собственника, включая negative controls. Requirements: MC-R001, MC-R005, MC-R008, MC-R010. Dependencies: MC-T008.

## Roadmap unification — 2026-12-18

- [ ] MC-T010 [inventory] Инвентаризация канонических дорожных карт всех проектов; реестр источников, версий, владельцев и неизвестных. Requirements: MC-R001, MC-R011, MC-R014. Dependencies: MC-T001.
- [ ] MC-T011 [controls] Единый машиночитаемый стандарт дорожной карты Arvectum; schema version, canonical source и критерии приёмки. Requirements: MC-R011. Dependencies: MC-T010.
- [ ] MC-T012 [controls] Унификация статусов и переходов; закрытие только по доказательствам, unknown/stale отдельно. Requirements: MC-R012. Dependencies: MC-T011.
- [ ] MC-T013 [controls] Унификация ID, иерархии и зависимостей; сохранение legacy ID и исключение двойного счёта. Requirements: MC-R003, MC-R004, MC-R011. Dependencies: MC-T011.
- [ ] MC-T014 [controls] Детерминированный валидатор; отрицательные тесты схемы, циклов, потерь, ложного закрытия. Requirements: MC-R011, MC-R012, MC-R013. Dependencies: MC-T012, MC-T013.
- [ ] MC-T015 [controls] Миграция по проектам без потери истории и требований; сверка до/после, обратимость, отдельные review. Requirements: MC-R004, MC-R011, MC-R014. Dependencies: MC-T014.
- [ ] MC-T016 [projection] Интеграция с существующим WSF-07A Collector и Company source watcher в пределах действующих контрактов; без второго сканера. Requirements: MC-R008, MC-R013. Dependencies: MC-T014.
- [ ] MC-T017 [queues] Автоматическое определение ready/blocked по зависимостям, полномочиям, доступам и свежести; причины и условия разблокировки. Requirements: MC-R012, MC-R014. Dependencies: MC-T012, MC-T013, MC-T014.
- [ ] MC-T018 [cadence] Автоматическая актуализация и выявление расхождений; идемпотентность, provenance, stale/unknown, без автоматического утверждения. Requirements: MC-R010, MC-R012, MC-R013. Dependencies: MC-T016, MC-T017.
- [ ] MC-T019 [projection] Сводный светофор AMC: всего, verified, in_progress, ready, blocked; детализация до задач, причин и источников; unknown отдельно. Requirements: MC-R007, MC-R012, MC-R014. Dependencies: MC-T015, MC-T017, MC-T018.
- [ ] MC-T020 [controls] CI каждого проекта проверяет стандарт, сохранность ID и согласованность статусов; не блокировать независимые работы без основания. Requirements: MC-R011, MC-R013. Dependencies: MC-T014, MC-T015.
- [ ] MC-T021 [cadence] Независимая сквозная приёмка всех активных проектов; точная сверка счётчиков, полноты, свежести, блокеров и негативных сценариев. Requirements: MC-R005, MC-R008, MC-R014. Dependencies: MC-T019, MC-T020.
