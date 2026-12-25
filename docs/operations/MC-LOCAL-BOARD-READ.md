# Local Git board receipt replay

The existing supplied-board receipt reviewer can consume exact text from
**explicit local Git objects**, without a network scan or repository discovery.
Use the same previously supplied board manifest; specify only already available
local checkout roots and exact commit SHA-1 values for the requested revision.
The CLI does not fetch, clone, enumerate files, resolve a branch such as main,
schedule, publish, admit a source, or change the historic snapshot.

```sh
python3 -m tools.company_mc_local_board_read INPUT.json > local-board-receipts.json
```

The JSON input has exactly three top-level fields:

- `schema`: `company.mc.local-board-read-input/1`;
- `prior_boards`: nonempty prior board receipt manifest accepted by the
  existing `company_mc_supplied_board_receipts` adapter. Each row has
  project_id, source_scope, repository, exact relative **tasks.md** path,
  base_commit, blob_oid, sha256 and bytes;
- `local_repositories`: object keyed by prior repository identity (case
  insensitive), where each value has `local_path` (absolute existing worktree
  root) and `commit` (exact 40-hex commit already present locally).
  Mapping a repository not in the manifest, aliases or a duplicate checkout
  is rejected; a repository missing from the mapping yields unknown.

The explicit Git tree entry must represent a regular blob at the exact
requested path. Raw bytes are read via the existing `native_spec_inventory.read_git`
in raw mode (preserving CRLF and UTF-8 bytes); compute and compare blob OID and
SHA-256, count bytes, timestamp the local observation, then use the existing
receipt adapter and its marker parser. Git commands run with no lazy fetch,
no allowed network protocols, no replacement objects and no inherited Git
environment. An absent/unreadable object or invalid UTF-8 yields unknown
counts and no fallback. The report omits board text, checkout paths and
error details. Only exact supplied paths are read; no added/discovered paths.

Output schema `company.mc.local-board-read-review/1` includes a typed
`missing` list and the existing `receipt_review` result, with exact
fingerprints, observed UTC, marker counts and scoped aggregate qualification.
A structurally consistent local observation is **not** evidence of current
remote main, task completion, external acceptance, complete coverage or
permission to execute. No writes or network are used; exit 1 for malformed
input, otherwise a report is emitted even if some observations are unknown.
The caller chooses where stdout is stored.

```sh
python3 -m unittest discover -s tests -p test_company_mc_local_board_read.py -v
```
