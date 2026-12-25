# AMC supplied-board receipt review

This is a data-only candidate, separate from the existing unchanged-source
`current_refresh/1` report. It does not read from the watcher or discover
repositories or paths; the caller supplies the prior exact board scope and
the current receipt metadata.

Each prior row identifies a project, source scope, repository, relative
`tasks.md` path, base commit, Git blob ID, SHA-256 and byte size. A current
receipt supplies the same identity, current commit, fingerprint and explicit
UTC observation time. Optional `board_text` is the exact UTF-8 source text;
if supplied, all three fingerprint components must match before the existing
marker parser is used. Text is not included in the result.

Missing receipt, changed receipt lacking text, or inconsistent content yield
unknown counts. An unchanged receipt without text does not reconstruct the
prior counts (the existing unchanged-source report handles those separately).
Only explicitly counted paths contribute to a complete scoped count; a
project/scope with missing counts has null totals. Primary and supplemental
sources remain separate, and duplicate repository/path identities or mixed
revisions are rejected. No complete project coverage, authentication,
business acceptance, source admission or runtime change is claimed.

`python3 -m unittest discover -s tests -p test_company_mc_supplied_board_receipts.py -v`
