# AMC owner register — absent contract linkage and navigation

Source-only follow-up to the existing owner workflow source (stage filters
and next-step cues). A genuine authorized V6 GET on 2026-12-31 showed 120
tenders, four wins, four signed contract cards, no canonical tender link on
those four contracts and no direct navigation between the existing records.
The active V6 registry module was still the former source without workflow
stage filtering. This increment is separate from V7 and does not install or
replace a runtime.

Where a won tender has a historical signing/execution mark but no admitted
signed-contract link, do not present the normal “check if a contract is
needed” instruction. State that linkage is unconfirmed, link to existing
contracts for reconciliation, and caution against creating another contract.
Only an admitted linked signed contract qualifies as contracted; historical
notes alone do not. A contract with an admitted exact deal_id can navigate
back to its card (full registry, independent of current filters). A missing
target is displayed as a missing target, not a broken link. An unlinked active
contract explains that independent contracts need no link and gives an
explicit navigation route to the existing won cohort, not an inferred pair.
No association is inferred by names or prices; no new command, CRUD, link,
approval, contract, handoff, lifecycle transition, archive, AWM action,
database or authority change. Existing forms and their approval boundaries
are unchanged. Registry tasks remain open; a real link requires documentary
identity or explicit owner attestation, current revisions and separate
authorized domain action.

Independent review F01 correction: an exact linked draft or archived contract
does establish the relationship but does not qualify the tender as contracted.
It now receives a forward link (archive explicitly labeled), a separate
non-active-signed status and the no-duplicate caution, even when historical
owner signing notes are absent. Preserve the existing preparation link label
for an actual handoff draft. Neither lifecycle counts nor form commands change.
