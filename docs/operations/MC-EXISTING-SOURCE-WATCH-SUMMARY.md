# AMC existing Company Source Watch summary adapter

The adapter consumes an explicitly supplied decoded report mapping, its
SHA-256 digest, and an optional explicit UTC assessment time. It validates
the existing report schema, exact historical baseline and coverage, review
signals, project identities, and false authority/business-state flags. The
digest must match the canonical JSON bytes emitted by the existing
`owner_status_watch.safe_save` serializer. This binds the supplied metadata;
it does not authenticate a live file or establish a natural calendar run.

Output uses the fixed `company.mc.existing-source-watch-summary/1` display
schema in the AMC offline reporter. Only timestamps, digests, coverage
counts, review signal counts and false flags appear in the output.
The historical 22-project / 35-reference source population, including five
delegated WSF-07A paths, is not the 23-project task-board population.
No label, repository head, source path, change detail or business stage
is copied into the summary. Unknown assessment time is null, not fresh.

No filesystem read, network call, scheduler, authorization, report mutation
or new scanner is part of the adapter. Existing Company watcher and OS
collector remain separate; producer/receipt authorization and operational
acceptance are unchanged.

`python3 -m unittest discover -s tests -p test_company_mc_source_watch_summary.py -v`
