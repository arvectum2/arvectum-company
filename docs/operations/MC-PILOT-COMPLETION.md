# Explicit AMC pilot completion projection (source-only candidate)

Base: `arvectum2/arvectum-company@cf2a8f7ce3d099961113139ece3885738cc2e6ac`.
The reviewed runner blob is `314535733f8f2cf4fbd470c73a304a3abfcdfd26`;
its operations guide blob is `551854a9c971d29b9728554d358e32990c4da756`.
These files, the producer, output format, and schedule are unchanged.

The runner publishes over a unique owner-only directory, writes the two
outputs, then publishes `receipt.json` last. The runner deliberately does not
replace an existing run or a latest pointer. This helper also does not have
a pointer, an output-parent argument, filesystem I/O, a CLI, or a scheduler.

Use only in an already authorized owner-private consumer. The caller supplies
an explicit bounded set of metadata for already-verified completions. Before
projection, the caller must independently establish scope, regular owner-only
artifacts in the same run, presence of the published terminal receipt, the
receipt's exact digest, and exact byte lengths and digests of both outputs.
A prepublication receipt or a status string alone is not a completion. This
helper cannot establish those preconditions and must not be used to avoid them.
No new live consumer is included or approved.

Pass each receipt's `schema`, `status`, `run_name`, `assessed_at`,
`prepared_at`, `watch_scanned_at`, `input_sha256`, and all three false flags
`remote_current_verified`, `actual_acceptance_verified`, `execution_authorized`.
Add only the verified receipt's exact-byte `receipt_sha256`. Do not pass the
raw receipt, output files, raw watch report, project/repository rows, paths,
or local revision observations. The allowed input cohort is bound to the
three existing runner input pins. Any additional operational wrapper pin is
outside the runner v1 receipt and this helper does not claim to verify it.

`select_latest_supplied_completion(candidates, expected_input_sha256=...,
as_of=..., required_prepared_not_before=...)` considers at most 1,000 supplied
rows. Supply both times in canonical UTC microsecond `Z` form. Set the
required floor from the intended run window, not from any candidate's time.
If no verified completion is in that window, the status is unknown even if
an older output is still within the watch's age limit. Newest is evaluated
only in the supplied set, not globally. For a valid latest row, the underlying
watch observation remains fresh at exactly 30 hours, matching the producer's
boundary. A newer future or stale record, malformed metadata or conflicting
identity never causes fallback to an older result. One terminal receipt digest
cannot bind two distinct run names; exact identical replay is idempotent. An unknown result contains
no run identifier. A fresh result contains only the basename, receipt digest
and timestamps; it is not permission to open/share, a business acceptance,
proof of scheduled launch, proof of complete source coverage, or proof of
current remote state. No output is automatically opened or delivered.

`python3 -B -m unittest discover -s tests -p test_company_mc_pilot_completion.py -v`

Validation: 12/12 on Python 3.12.16; eleven synthetic selection tests and one
in-memory integration through the exact runner's `prepare_run` using the
pinned source tree's synthetic fixture and independently verified Git blob IDs.
No actual report, receipt, runtime, job, credentials, or private local repository
contents were read or executed. Fixture artifact bytes remain synthetic.
Controlled runtime diagnostics and owner acceptance remain independent.

R1 independent review F-01 found an inconsistent relation between the same
terminal receipt digest and two distinct run names. R2 adds only reciprocal
identity binding, both order regressions, and corrects formerly duplicated
synthetic fixture digests for distinct runs. No producer or runtime changes.
