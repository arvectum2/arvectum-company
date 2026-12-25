# Supplemental source observations for project briefs

For MC-T003/T010, use the same explicit identity registry as
`project_brief_counts` and attach `project_source_supplements` by project ID.
The local card and its local aggregate remain unchanged. The two supplemental
scopes are public remote main observed at an explicit commit, and an isolated
local commit not established as canonical. Each source observation has its own
commit and source report SHA-256. Public GitHub owner/repo IDs are canonicalized
case-insensitively; URL/clone spellings are rejected. Isolated IDs stay opaque.
The algorithm checks input shape, identity
uniqueness and supplied totals, not the authenticity or freshness of a pin.

Counts within each scope are partial source diagnostics. Null means unreported;
zero means explicit observation. The number of known observations accompanies
each metric. No sum across scopes or against the local denominator is produced.
An empty supplement list means no additional observation supplied, not no work.
The helper does not infer a current remote state, task closure, acceptance,
execution authority, or complete Company coverage. Tests use fictitious data.
