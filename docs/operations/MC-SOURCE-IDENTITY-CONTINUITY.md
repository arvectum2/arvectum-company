# Partial source-identity continuity

`compare_source_identity_continuity(before, after)` compares two explicitly supplied
lists of observation rows. It complements the strict native package comparator:
each row preserves its `project_id`, `source_id`, and `source_kind` (native, legacy,
historical), with unique `task_ids` and `requirement_ids` lists (or null for
unknown). `unresolved_markers` records the caller's known unresolved checklist
diagnostic count; null is unknown.

The function reports supplied sources absent after, known missing IDs and
unknown fields. Known zero counts are not interchangeable with unknown counts.
Nonzero/unknown unresolved markers and an empty before list prevent an
unqualified no-loss result. New native rows do not substitute for retained
legacy or historical scope identities. Results are deterministic; inputs are
not changed. Added scopes do not constitute proof of baseline completeness.

This is a structural comparison candidate for MC-T005/MC-T015, not a source
scanner, migration procedure, actual acceptance, source admission or proof of
complete Company coverage. It checks no titles, statuses, evidence or history
contents beyond the supplied explicit identities and diagnostic counts.
