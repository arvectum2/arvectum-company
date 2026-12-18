# Mission Control — specification candidate

Draft / not approved. AC-406/407 baseline. No new authority, release, or production admission.

## Requirements

- MC-R001 — Полный охват активных работ, включая ожидания и приостановленные проекты; unknown явно виден.
- MC-R002 — Каждая веха ссылается на спецификацию и критерий приёмки.
- MC-R003 — Стабильные ID задач и подзадач, родитель, требования, зависимости, источник.
- MC-R004 — Не терять ранее зарегистрированные ID; отмена/замена прослеживается.
- MC-R005 — Закрытие только по доказательству конкретного критерия; технический PASS не равен внешней приёмке.
- MC-R006 — До исполнения проверить spec/plan/tasks; после исполнения сверка, найденные пробелы возвращаются в очередь.
- MC-R007 — Mission Control отражает актуальные следующие действия и состояние, без скрытой authority.
- MC-R008 — Сохранить договорные/финансовые/релизные approvals, конфиденциальность и Company/Product/OS boundaries.
- MC-R009 — Пропорциональный полный/лёгкий профиль Spec Kit, без потери legacy IDs.
- MC-R010 — Автоматизированная актуализация после значимых изменений и в AC-407 cadence.

Acceptance: explicit source inventory, exact coverage checks, immutable evidence references, no silent loss; no representation of external acceptance without its own evidence.

## Owner-directed roadmap unification — 2026-12-18

- MC-R011 — Единый версионируемый машиночитаемый формат всех проектов; канонический источник, стабильные ID, иерархия, зависимости, критерии и история без потерь.
- MC-R012 — Детерминированные статусы verified/in_progress/ready/blocked; отдельные unknown, stale и исторические dispositions; доказательства, причины блокировки и условия разблокировки.
- MC-R013 — Переиспользовать существующие Collector и source watcher без дублирования; автоматическая сверка, CI и read-only AMC projection без обязательного ИИ и без расширения полномочий.
- MC-R014 — Полный охват портфеля, сверяемые счётчики без двойного учёта, детализация до источника и независимая сквозная приёмка.

Counting: one declared non-overlapping task granularity per project; exclude cancelled/superseded from active denominator, retain history. Unknown/stale are explicit and prevent claiming a complete four-way partition. No inference of live execution from a commit.
