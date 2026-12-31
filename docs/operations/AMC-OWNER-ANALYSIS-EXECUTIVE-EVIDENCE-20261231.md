# AMC analysis card — readable evidence in executive summary

Source-only incremental owner UI improvement, 2026-12-31. Scope: the
existing “Кратко о закупке” section; the typed field catalogue, source
facts, review history, analysis/registry revisions, mutation interfaces,
forms and production configuration remain unchanged.

The detailed field rows already distinguish missing evidence. The executive
summary previously showed a generic “Не установлено” (or “Расчёт не
зафиксирован”) for each unknown key field, losing that distinction at the
point where the owner makes decisions. It now renders the admitted coverage
label in that summary: a searched document packet with no value found,
not yet reviewed, source unavailable, pending review, or no recorded review.
A catalogue placeholder is “Не заполнено”, not an attempted search.
A recorded qualifying condition is not an asserted typed value.
Computed estimates retain the explicit “Расчёт не зафиксирован” label
where a real estimate is absent. Conflicts and not-applicable values remain
distinct. The existing provenance caption remains separate from independent
verification: “сверено” is shown only for a KNOWN observation with VERIFIED
and review_required=false. Absence of that mark does not establish verification.
No current legal status, owner decision, economic calculation or review is
inferred. Raw source IDs, hashes, timestamps and document details remain
available in the existing collapsed details, not in the executive summary.

Acceptance: synthetic actual-card positive/negative tests cover every above
distinction, including retained field/placeholder counts and details, plus
normal and optimized Python 3.15.3 owner-analysis regressions. The native
company roadmap remains open; no production installation or closure claimed.
