# 002 / Git-first source-watch transport — review candidate

Status: implemented in isolated branch; not deployed or approved for a new production release. Owner direction 2026-11-21: reduce dependence on GitHub REST rate limits and use Mac mini local Git access.

## Inputs and business meaning

The 2026-11-20 exact Company baseline (22 projects / 51 actions / 35 refs) remains pinned. WSF-07A already owns eight exact repository/path locators and must not be polled again for those paths. The Company observer reads remaining eligible references and emits candidate review signals only, never business completion or owner approval. Private/local/branch-only evidence remains uncertain/manual.

## Design

For each admitted public canonical GitHub repo, use anonymous Git smart HTTPS `ls-remote refs/heads/main` and, only for required comparisons, a bounded private bare cache on Mac mini. Fetch a shallow, partial `main` history and verify exact SHA, ancestry and changed paths with `git diff --name-status -z -M`. For a bounded Git failure, use the existing exact-URL anonymous REST GET. Do not reuse browser login, human tokens, SSH agents, credential helpers or user Git configuration. No checkout or mutation of product repositories, no new listener, no GitVerse substitution without independent authority verification. The private cache is disposable and has no authority; append-only candidate reports remain separate.

Source errors preserve previous evidence and remain visible. A Git HEAD or changed file is **not** evidence of task acceptance. The existing approved source pin, service principal, schedule, backup and action boundaries stay unchanged. An unavailable private repo is not marked fresh.

## Verification / activation gate

- Unit tests: allowlisted routes, exact SHA/pinned predecessor, transport and REST fallback, no credentials, no status mutation.
- Mac mini anonymous Git proof: complete for 8 WSF-07A roadmap files and a Company comparison against three selected repositories.
- Full Company isolated dry run: 22 projects, 14 additional repos, 13 accessible HEADs, one non-public/not-found, no transient repo errors; manual-source uncertainty remains (2026-11-21). No live report or business state was changed by this proof.
- Deployment requires separately reviewed exact branch/release, approval of transport-cache side effects and correct source handling, a guarded service update and read-after-write confirmation.
- A combined Mission Control view of Company source-watch candidate reports and WSF-07A authoritative Inbox needs a separately admitted, read-only cross-system report contract. It must never auto-update the approved WSF-05 business queue.

Approved bounded implementation/deployment scope is recorded by `docs/governance/decisions/DECISION-2026-11-21-SOURCE-WATCH-GIT-FAILOVER.md`. This approval does not replace operator-side live checks.

### Complete native comparisons with large file sets

An ancestry-verified native Git diff may contain 300 or more changed files.
When the existing output bound and full NUL framing are satisfied, the Git
reader emits only the exact approved baseline paths for that repository and
predecessor, with both endpoints retained for matching renames. The watcher
rejects a scoped response unless every watched path for that comparison is
covered and every returned file matches that scope. The anonymous REST
300-file cap, source/baseline pins, stable head checks, output and network
limits, delegated positions, report shape and authority are unchanged.
An empty scoped result is unrelated repository activity, not task completion.
The native scope key is reserved: it is explicitly rejected at HTTP ingress
and at the Git reader fallback boundary.
A successful fallback for main supplies the validated comparison head,
though not extra authority. Each new head query clears any cached pin; a
failed or malformed fallback cannot authorize a comparison against an older head.

### Candidate 43-ref review scope, 2026-12-27

The exact separate board addendum proposes eight public native task-board
locators over seven already-existing project identities. Historic WSF-05
snapshot bytes, 22-project/51-action scope, old 35 references, five delegated
WSF-07A locators and all business statuses remain unchanged. The candidate
adds source drift evidence, not source-derived task completion. The explicit
expanded collector requires the original pinned bytes, addendum bytes and
a caller-provided transport; the strict expanded sanitizer independently
matches all 43 project/source tuples, historic stages, schema, digests,
coverage and flags. Its output is version 2 review-only. The default watcher
CLI, old /1 sanitizer, launchd, publisher and old aggregate remain unchanged.
No expanded report is written to the existing 35-ref report directory by this
candidate. A later admitted native rollout requires separate owner scope
approval, verified AWM/AMC consumer compatibility and natural schedule evidence.
