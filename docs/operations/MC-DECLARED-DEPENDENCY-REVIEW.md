# MC declared dependency review (MC-T017 source-only substep)

This source-only projection adds a narrow structural dependency view to the
existing Mission Control traceability validator. It neither reads new sources
nor changes task states or the owner panel. It covers the declared dependency
portion of MC-R012/MC-R014 only, not authority, access, freshness, or actual
readiness. MC-T017 and MC-T019 remain open.

Use `projectDeclaredDependencyReview(texts, held)` from
`tools/company_mc_declared_dependency_review.mjs`. Supply the exact UTF-8
texts `ledger`, `prior`, `spec`, and `board` and the independently held
Git blob OIDs for these fields plus `source_commit` and `prior_commit`.
The caller owns authoritative commit-to-blob mapping, source custody and the
meaningfulness of the baseline. The projection checks the supplied bytes
against the held Git blob pins, rejects duplicate JSON keys, applies the
existing MC structural gate (including the R2 explicit-board-link check),
and returns only IDs, declared states, direct unsatisfied declared dependencies
and count conservation. It emits no source description, evidence reference,
path or private text. Malformed, unpinned or structurally rejected input
returns HOLD with no counts.

A dependency whose declared state is not `verified` needs review. A cancelled
or superseded dependency requires explicit disposition/link review; it is not
silently treated as fulfilled through a successor. A declared `verified`
dependency is not independently authenticated by this projection. A task
with no unverified declared dependency is **not** deemed ready: all actual
readiness, authority, access, freshness and acceptance remain unassessed.
Cancelled/superseded IDs remain visible but are excluded from active ID counts.
These are counts of registered MC IDs, not a portfolio task denominator; nested
IDs cannot be used as a nonoverlapping portfolio count without a separately
declared granularity.

No CLI, file I/O, scanner, scheduler, source repin, runtime change or state
transition is included. Run the synthetic tests with:

    node tests/test_company_mc_declared_dependency_review.mjs

## Exact historical source verification

Base public source `cf2a8f7ce3d099961113139ece3885738cc2e6ac`;
`specs/001-mission-control-roadmap-traceability/traceability.json` blob
`a98e2d1fe52777338880d6550f3b46346e81ba4e`, board blob
`514bd62f9ab22c2fcbb95384c7b7b1f525615f5c`, spec blob
`ad509510c15e4c04d9daa9bc5ec2db372ae0305f`. The accepted combined R2
`tools/roadmap_traceability.mjs` blob
`26cdaa5f62cc9ea99744b6917bc4c5b02177dad0` was reconstructed and verified
for integration testing. The exact historical ledger declares 21 open IDs,
20 with unverified declared direct dependencies and one without (MC-T001).
No ID is assessed as truly ready. This is a pinned historical structural
observation, not a current project or business status assertion and not a
count tied to a later direct AMC report. No actual private records or job were
read or run for this component.
