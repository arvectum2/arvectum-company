# Explicit local pilot report postprocessor

Reuse the existing Company Source Watch **sanitized summary**, the selected
prior exact task-board manifest and the existing local board reader. This
postprocessor does not discover repositories, fetch, resolve a branch,
read the protected watcher report directory, run a collector, set a
schedule, or mutate the historical/current-refresh data or any authority.

```sh
python3 -m tools.company_mc_pilot_report PRIOR_INVENTORY.json PRIOR_REPORT.json WATCH_SUMMARY.json PILOT_CONFIG.json > pilot-report-input.json
node tools/company_mc_offline_report.mjs pilot-report-input.json > pilot-report.html
```

Four explicit UTF-8 JSON files:

1. `PRIOR_INVENTORY`: exact sealed
   `arvectum.company.mc-task-source-inventory-candidate/1`, with
   projects[].project_id, label, repository, commit and boards[] exact
   path/blob_oid/sha256/bytes. Its file SHA-256 must equal the prior report's
   base_inventory_sha256. Only pilot rows with the existing selected native
   board coverage and exact prior pin/count are used.
2. `PRIOR_REPORT`: existing base or expanded offline renderer input with
   the validated brief projection, supplementary source layer and any
   current_refresh. All old fields other than the two optional evidence
   layers remain data-equivalent.
3. `WATCH_SUMMARY`: the explicit sanitized
   `company.mc.existing-source-watch-summary/1` already supported by the
   renderer. Its approved historical 22/35 scope, source/report digest
   shape, flags, timestamps and known/unknown review counts are checked.
   It does not supply local commits or establish current remote heads.
4. `PILOT_CONFIG`: exact object with
   `schema="company.mc.pilot-local-read-config/1"`,
   `pilot_projects` (unique exact current labels) and
   `local_repositories` (the existing reader's repository-to-object map:
   local_path = explicit absolute checkout root; commit = exact 40-hex
   commit already present locally). The caller resolves its chosen known
   local tracking refs before this invocation if appropriate. No branch
   resolution, fallback to public head, network access or implied approval
   occurs in this script. A separate caller can use the public no-I/O\n   `pilot_board_manifest(inventory, report, config, inventory_sha256=...)`\n   with an empty local_repositories map to validate exactly which prior\n   repository identities are in scope before choosing local refs. Missing mappings or unavailable objects stay
   unknown. Selecting a project without exact earlier board pins is an
   input error, rather than inventing scope.

Existing local receipt observations for nonpilot projects, if present, are
retained without recomputation; the selected pilot layer is replaced by
new point-in-time local receipts. Mixed repository revisions or overlapping
prior paths are rejected rather than merged ambiguously. Output is the
prior JSON plus the supplied source_watch_summary and a bound
local_board_review accepted by the existing HTML renderer. The combined
receipt SHA-256 is computed over deterministic UTF-8 JSON plus LF; pilot
provenance keeps the fresh/previous receipt hashes, supplied watch report
hash, explicit pilot labels and retained path count. No raw board contents
or local checkout paths are output. Unobserved projects and incomplete
scoped counts remain unknown; neither the historical remote refresh nor
any source status is promoted to live remote main or acceptance.

Exit 1 on malformed input without emitting a partial report; exit 0 emits
the JSON even when local readings are incomplete. The caller chooses
stdout destination and any external scheduling separately.

```sh
python3 -m unittest discover -s tests -p test_company_mc_pilot_report.py -v
```
