# AEC-001-033: declared-version comparison of shared technologies

The pure `compare_declared_versions` function complements the declared-stack
overlap helper. It accepts explicitly supplied repository owner/name,
dependency_names and technologies rows with package and declared_versions,
the latter matching the existing AEC stack matrix shape. Missing or empty
version declarations and unsupported/redacted strings become unknown. An
observed mixture of recognized and unknown constraints remains partial.
Only simple numeric version constraints from the existing technology
allowlist appear in the output; no arbitrary reference strings are printed.

For each observed shared technology, the report includes exact textual
constraint sets and coverage by declaring repository. Different complete
sets are review candidates, not proved conflicts; matching complete sets
do not establish equal installed versions or runtime compatibility.
Unobserved repositories and unrelated technologies are not counted as
having no dependencies. The helper does not authenticate pins, query
repositories, inspect deployments, change policy, or make extraction
decisions. It does not claim actual portfolio coverage.

`python3 -m unittest discover -s tests -p test_aec001_declared_versions.py -v`

All examples in tests are fictitious. AEC-001-033 remains open until actual
source/runtime coverage and the remaining comparison surfaces are verified.
