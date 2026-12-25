# Owner-private AMC report pilot runner

One **separately authorized** local invocation using existing Company Source
Watch evidence. This is not a new source scanner or an authorization to read
private reports. Do not invoke it on the owner's device before the exact
input/output scope and code release are approved. No installation, launchd,
new service, source repin, remote read, WSF-05 or WSF-07A admission is included.

From the pinned, reviewed code checkout on the selected Mac mini:

```sh
python3 -B -m tools.company_mc_pilot_runner \
  --inventory /approved/prior-inventory.json --inventory-sha256 EXACT_SHA256 \
  --base-report /approved/base-report.json --base-report-sha256 EXACT_SHA256 \
  --config /approved/pilot-config.json --config-sha256 EXACT_SHA256 \
  --watch-reports /approved/existing-watcher/reports \
  --output-parent /approved/private/pilot-output
```

The paths above are placeholders, not approved paths or an installation command.
Provide only the exact authorized files and existing owner-only directories.
The runner requires all three explicit inputs (regular owner-only files,
non-symlink paths, at most 1 MiB each) to match their expected raw SHA-256.
Use an exact pinned review code checkout; Node is the known fixed
`/opt/homebrew/bin/node` executable. The existing renderer is called with the
prepared JSON via stdin in memory, not a new renderer or arbitrary executable.

Config schema `company.mc.pilot-runner-config/1` has exactly `schema`,
`pilot_projects` (unique explicit labels) and `local_repositories`. Each mapping
is the prior repository slug within the selected pilot manifest, with
`local_path` (exact absolute existing worktree root) and `revision` (either
`refs/remotes/origin/main` or a supplied 40-hex commit SHA). A tracking ref
is resolved read-only at invocation, then passed to the existing exact local
board reader. No missing ref falls back to an older supplied hash. A supplied
hash is not claimed present until exact local board evidence is observed.
Unknown local refs remain unknown; local tracking evidence is never current
remote main. Existing watcher Git cache and service paths are not valid
local worktree mappings.

The selector reads only one latest report in the explicitly approved watcher
report directory; the summary adapter validates and sanitizes the existing
22/35/5 envelope. Its filename timestamp and report timestamp must agree
exactly. The selected report must not be in the future or more than 30 hours
old at assessment or preparation completion, and no older report is substituted.
The 23-card base retains its earlier local/remote scopes; only
`source_watch_summary` and the pilot-owned local review layer are replaced
through the existing postprocessor. No raw watcher report or local checkout
paths are reproduced in the generated output.

Only after validation and in-memory HTML generation, create an exclusive
new mode-0700 `amc-pilot-<UTC timestamp>` directory under the existing
authorized owner-only output parent. Write mode-0600 `report-input.json` and
`report.html`, flush them, then publish `receipt.json` atomically with an
exclusive hard link from the flushed pending receipt. The receipt records
exact input/output digests, source report digest/time, assessment/preparation
times and local revision evidence; its presence with matching digests marks
a complete run. A crash before receipt publication may leave an incomplete
directory, never a successful report. No existing run or latest pointer is
replaced. A normal error removes only files created in that newly reserved
directory when possible.

Exit 0 prints a small completion JSON with the new run name and receipt
digest; exit 1 prints a fixed failure code without private paths. An invalid,
missing or stale watcher observation publishes nothing. To use the report,
open the new local HTML only in the owner's permitted environment.

`python3 -m unittest discover -s tests -p test_company_mc_pilot_runner.py -v`

Synthetic tests cover preparation, local unknowns, no overwrite and receipt
publication; no live source reads or network. Actual owner-private invocation
and any scheduling require separate approval and verification.
