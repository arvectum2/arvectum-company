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

## Project identity and older evidence (MC-T001 / MC-T010)

Keep the [2026-11-20 owner queue](OWNER-WORK-QUEUE-PROJECTION-2026-11-20.md)
(22 projects, 35 source references, 51 action references) intact. The
[Company roadmap](../roadmap/ROADMAP.md) records AWM as a separate P0 project.
The 23-card reconciliation candidate adds AWM beside the 22 original rows;
it does not change what the existing source watcher observed or the approved
WSF-05 source. Do not relabel its historical counts as 23-project coverage.

| Identity | How to reconcile supplied evidence |
|---|---|
| AWM | Keep a separate card with its own roadmap and source pin; do not merge it into Company or Corporate Site. |
| Балтика / DealForge | Keep separate identities. The Company snapshot assigns both to the `deal` repository, but general DealForge roadmap evidence does not observe the Балтика opportunity. Require a source specific to the opportunity, or leave it unknown. |
| 1С Lab / Brand Identity | Preserve earlier isolated or design-branch references. They do not fill a missing current canonical observation. |
| `PORT-005` Calculator / `PORT-006` Doors Parser | Both are `contain` in the [portfolio](../portfolio/PORTFOLIO.md); retain coverage rows. Contained is not retired, and missing roadmap evidence is not zero. |
| Discount Parser / MAX2TG | The portfolio describes trigger-based freeze and maintenance respectively. Keep these dispositions separate from source freshness and historical-only evidence. |
| Arvectum AI Company / Arvectum Tools subviews | The Company offer is not a separate project; Tools subviews do not automatically become separate portfolio nodes. Do not count aliases or expand membership based on source paths. |

For a historical, cancelled, or superseded scope, record the disposition from
an attributable source, preserve the original IDs and evidence, and exclude
it from current task totals where the approved counting rules require.
An unavailable source, a held project, or a stale historical pin is not
evidence of retirement. See the [counting rules](../../specs/001-mission-control-roadmap-traceability/spec.md).
For an unresolved mapping, the next input is a confirmed project identity,
its own exact canonical source path and revision, and the accountable role
or explicit unknown. Do not fill gaps using a neighboring project or the
old snapshot. MC-T001 and MC-T010 remain open until the missing evidence is
reconciled.

### Source locator reconciliation — PORT-004 Creative Test Agent (2026-12-27 MSK)

Company source pin: `cf2a8f7ce3d099961113139ece3885738cc2e6ac`. The historical portfolio locator `arvectum/creative-test-agent` (`docs/portfolio/PORTFOLIO.md`, blob `d22a28d0a629478715d4f9c70f02b38e70d36c11`) returned HTTP 404 through the authorized GitHub connector. Preserve it as historical evidence; the response alone does not prove repository deletion or a rename.

The tracked `docs/operations/LIVE-WORK-RECONCILIATION-CANDIDATE-2026-11-20.json` (blob `446cdd320c0a40a77fe5c77aaa7b98dc1eeb71c0`) explicitly maps `creative-test-agent`, `docs/roadmap/CURRENT.md`, ref `161e27f0d42877af75c68b683753ca031f47fc99`. Exact installed repository identity `arvectum2/creative-test-agent` was observed as public, with `main` at the same full commit. The mapped path was read at that full commit and returned Git blob `47a9526ec4de67c1e36a4a60dc301c691553c0ac` (24 lines). The public remote observation binds this path and pin; it does not establish that every historical alias or local checkout is equivalent.

Literal Markdown checkbox markers: 0 unchecked / 0 checked; native `Txxx` checkbox rows: 0. This is a roadmap view, not an established task-board grammar or complete task inventory. The primary inventory identity set was not independently corroborated; no new primary or supplemental board count is admitted. Preserve the 23-project denominator and existing scope counts; make no task-closure, acceptance, execution, commercial or coverage claim. No Git/runtime changes to observed project; no new collector; no raw task text retained in this note.
