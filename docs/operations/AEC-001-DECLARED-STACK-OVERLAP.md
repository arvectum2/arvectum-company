# AEC-001-033: comparison of supplied stack declarations

This source-only helper extracts the shared dependency and cross-repository
GitHub Actions reference aggregation from draft PR #47. It does not collect
records, inspect repositories, change workflows, or execute dependencies.

Input is a list of declaration records with a repository owner/name identity,
`dependency_names`, and `common_github_action_refs`. Repository names are
case-normalized and duplicates are rejected; incomplete rows are rejected
rather than treated as zero. Only the original technology allowlist and
standard actions version labels or full SHA refs appear in the report.
Unclassified references are counted, never printed; their presence means an
empty recognized drift list does not establish equal references.

Shared means a declared package occurs in at least two distinct supplied
records; drift means more than one reference for the same action across at
least two records. This is not runtime compatibility, semantic duplication,
security policy, a recommendation to upgrade, or evidence of coverage.

`python3 -m unittest discover -s tests -p test_aec001_stack_overlap.py -v`

AEC-001-033 remains open for actual source coverage and semantic/runtime
comparison; AEC-001-034 and AEC-001-035 remain open.
