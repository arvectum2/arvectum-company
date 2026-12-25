# Direct dependency explanations (offline)

`tools/company_mc_dependency_explanations.py::explain_dependency_observations`
takes an explicit task-marker map (from the existing
`task_marker_observations` helper) and optional same-board
`task_dependency_observations` result. No source discovery or new scanner.
The projection checks identity/marker consistency and the supplied literal
edge list and retained literal declarations; it rejects contradictory matched,
unresolved or explicit-none records. Duplicate and malformed declarations are
not reinterpreted into edges.

Explicit no-prerequisite declarations, matched references with unverified
acceptance, and incomplete/unknown declarations are distinct. Each matched
reference retains the target's observed open, checked-unverified or unknown
marker and a reason code; missing/duplicate/self references retain their
literal diagnostic reasons. Null means no usable observed dependency list;
an empty list occurs only in an explicitly usable declaration, and is not
an acceptance decision. Missing graph has a null edge count.

This is a direct-reference explanation, not a transitive graph validator,
execution order, real ready/blocked queue, or assessment of permissions,
access or freshness. It does not authenticate source data or establish task
closure even when all prerequisites have checked markers. Inputs are not
modified; extra source text is not reproduced. MC-T017/MC-T019 remain open
as full operational tasks.

`python3 -m unittest discover -s tests -p test_company_mc_dependency_explanations.py -v`
