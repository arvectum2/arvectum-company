# Native board dependency chain (MC-T014/T017 partial)

Each already supplied literal same-board task observation is checked through
the existing direct explanation validator, with matched edges, unresolved
declarations and marker identity checks preserved. Iterative reachability
exposes transitive prerequisite IDs without repeated path enumeration.
A mutually reachable set is reported as an observed literal cycle component;
a separately retained explicit self-reference is a singleton cycle and does
not change the matched-edge count. Downstream rows reaching an observed cycle
are distinguished from members of the cycle itself. Unknown declarations
remain visible even when a cycle is observed. A missing graph has null
reachable IDs, cycle groups and edge counts. A checked marker is not verified
acceptance; a complete reachable literal chain is not proof of ready work.

This scope is deliberately one native board, not a validated cross-project
DAG, task order or real ready/blocked queue. It provides a structural substep
of MC-R012/R013/R014; roles, authority, access, evidence, freshness, canonical
source admission and operational readiness remain outside this module.
MC-T014 and MC-T017 remain open in the full roadmap. Cancellation,
supersession, missing source and unparsed markers are not silent closure.

No filesystem or network scanner, scheduler, execution, root projection or
business state change is introduced. Consumers supply their existing held
board text and separately own source provenance. The helper intentionally
does not make an independently authenticated remote-current assertion.

Tests: `python3 -m unittest tests.test_company_mc_native_dependency_chain
tests.test_company_mc_dependency_explanations tests.test_native_spec_dependencies`.
Native held source is validated separately through exact Git blob and bytes.
