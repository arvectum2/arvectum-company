# Plan — AMC-003, UI единого поиска закупок

SOURCE DESIGN; последовательные зависимости, но параллельная работа над synthetic UI и TA source contract возможна. Нет production допуска и новых сборщиков. Цель — один нормальный интерфейс, не очередная runtime overlay.

| Этап | Работа / владелец | Выход и gate |
|---|---|---|
| P0 | TA: инвентаризация существующих public/restricted источников, таблиц/редакций, лотов/видимости, текущих привязок к private records; AMC: согласовать UI/semantic contract и базовые пресеты | `designed` / `implemented` / `live` раздельно, не считать прежние profile-filtered candidates полным корпусом. Подтверждённая схема, migration/backfill plan, ACL classification; никакого копирования tenant records. |
| P1 | TA: расширить существующий предметный canonical projection, append-only revisions, official aliases, visibility/ACL; passive ingestion в пределах допущенного охвата независимо от пресетов | Один владелец записи и identity; old data сохранены, versioned reversible migration, изолированные fixtures, mixed public/private; источник/документ/лот/unknown provenance. Работа и приёмка по TA-013/014/016, не дублировать здесь. |
| P2 | TA: серверный indexed read-only typed query, pinned snapshot/cursor, facets and unknown contract, tenant-safe counts/search; DP: authorized collection-specific retrieval и citation anchors | Contract tests с эталоном и 3 tenant ACL, document attribution, pagination/dedup, измеренные границы. Не делать query напрямую в БД из AMC; не подключать paid dependencies и не обращаться к источнику для запроса. |
| P3 | AMC: один «Поиск закупок» / «Мои закупки»; пользовательские чипы/мобильные фильтры, card/table, навигация и evidence detail; TA/SaaS: org/personal saved filter persistence/rights | Реальная форма из согласованного typed query; fixture сначала, distinct scope/date/status/NMC, canonical add/readback, две default profiles, safe errors. Сохранить действующие V7 sections до паритета; old registry lifecycle unchanged. |
| P4 | Independent acceptance: actual read-only query/search over admitted real corpus, current coverage/scope and ACL; exact reversible coherent AMC release with protected input and owner approval | AC01–08, реальные rows/cites/facets для принятых источников, third-tenant negative, no regressions DTR/Sionika/registry/AWM, exact preimages/rollback, измеренная latency. Если upstream не готов — HOLD, оставляем V7; не объявлять product complete. |

## Минимальный интерфейсный инкремент

Начать с title/description, law/source/method/status, dates, customer/region/price и простого сохранённого фильтра, если TA подтвердил выдачу этих полей. Документные совпадения, OKPD2, позиции, договорные исключения подключать по подтверждённым schema/provenance; отсутствующие не отображать активными фильтрами. Не брать ложный знаменатель из DTR 3/16 или из `max_results`. Правило «показать в UI после проверенного контракта» сохраняет скорость без потери точности. Сценарий MVP не допускает утечку закрытых данных и не означает весь рынок.

## Проверки и эксплуатация

Synthetic real-shaped fixtures без customer data, CPython 3.15.3, existing routes tests, responsive UI на 320/393/768/1440. Измерения p50/p95 и целевые бюджеты отдельно от субъективной скорости. Результаты source tests и actual acceptance разделены; ни один шаг не даёт сам по себе разрешение на migration, source access, production или смену защищённых правил. Commit/push normal review branch local + GitHub/GitVerse; main и live меняются только по действующему допуску.
