# Explicit linked-board supplement expansion

This offline adapter replaces manual grouping of already observed linked
task-board rows. It accepts exactly two explicitly selected UTF-8 JSON files:
the existing validated offline report input and the pinned
`arvectum.company.mc-linked-board-and-roadmap-evidence/1` report.
It reads no source repository, discovers no paths, fetches nothing, and
does not run a collector, change authority, or update an admitted report.

```sh
python3 -m tools.company_mc_linked_board_expand PRIOR_REPORT.json LINKED_BOARD_REPORT.json > expanded-report-input.json
node tools/company_mc_offline_report.mjs expanded-report-input.json > expanded-report.html
```

The prior report must have a sealed brief/inventory binding and the
existing `project_brief_counts` and `project_source_supplements` outputs.
The linked report supplies explicitly pinned public board paths, source
links, observed UTC, exact repo/commit/blob/SHA/byte metadata and parser
counts. Each row must identify a new disjoint project from the earlier
registry with no native board observed in the checked path and no prior
supplement. Unique repo/commit/path rows are grouped by project with one
public repository and exact revision per group. The sparse marker-count
dictionary from the supplied exact board parser is checked against the
reported ID/occurrence/duplicate/unparsed totals; absent categories within
that conserved dictionary mean no such marker observed. Unreported values,
including literal requirement definitions, remain null.

This renderer has one supplemental as-of date; therefore linked rows
must share the existing supplemental date. A later date must not silently
relabel earlier observations. The local brief, its summary and any
previous current-refresh or other report data remain unchanged.
The existing supplement projector recomputes separate scope totals; the
expanded supplement uses a deterministic manifest SHA-256 over canonical
UTF-8 JSON plus LF. The embedded source_report_manifest records exact
prior/linked input hashes, prior source-observation pins, the new board
fingerprints/explicit source links, and grouped observations. All rows
reference this combined manifest hash; the original prior report's
identity and row provenance remain visible there. The manifest does not
contain raw board text or roadmap context claims.

This is structural reconciliation of supplied evidence, not independent
authentication or proof of current remote main, completeness, task
completion, external acceptance, or permission to execute. Existing
unknown and isolated source observations stay separate. On malformed input
the CLI returns nonzero with no partial output; the caller chooses where
stdout is stored.

```sh
python3 -m unittest discover -s tests -p test_company_mc_linked_board_expand.py -v
```
