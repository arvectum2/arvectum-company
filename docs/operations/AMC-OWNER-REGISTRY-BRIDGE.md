# AMC owner registry bridge — explicit source-only integration

Exact domain acceptance targets: separately admitted Tender Agent owner_manual_register and AWM contract_master / PostgresRepository. Optional independently admitted AWM publisher. The existing H8/H9 owner
server default is unchanged, GET/HEAD only. No live DB configuration,
credentials, route admission, migration or scheduler supplied.

The embedding factory compose_postgres_owner_registry requires an already
verified OwnerBinding, matching TA OwnerPrincipal, explicit scoped SQLAlchemy
session factory, exact injected domain modules, and for Arvectum a separate
internal ContractWriterPrincipal. The browser only submits owner-authenticated
server-side forms; it never sees DB credentials, direct SQL, internal role,
raw external documents or unscoped API. The factory opens no connection at
construction. The caller must configure the approved internal domain session
and its least-privileged service roles; no production connection is inferred.

The explicit REQUEST_AWM_PREPARE button appears for a new owner-attested
Arvectum web-maintenance WON without a historical signed/active statement or
active preparation. WON alone never creates a contract. TA command and
internal consume_prepare run in one caller-owned Session.begin when the
admitted consumer is injected. It validates the returned DRAFT/PREPARATION
receipt against exact org/deal/event/revision/contract IDs. On failure the
explicit request rolls back, the prior committed win remains. Replay is
idempotent. The post/redirect GET uses current owner-scoped ACK and actual
matching AWM row, not the original immutable pending receipt. Unmounted
prototype without a consumer displays pending but cannot acknowledge/create
the record. AWM technical monitoring and activation are not touched.

Legacy statement fields are read separately from actual award or AWM record.
Manual procedure/source/lot/EIS/ETP values do not establish verified source
identity; stable server-generated manual identity is request-derived.
Submitted bool independent from time and amount, date-only preserved, no UTC
invention; no automatic external submission. Audit metadata bounded, old
versions retained. Existing signed evidence is not demoted by phase change;
owner signature assertion hashes the exact authenticated form action,
not a legal signature or source document hash. AWM archive/restore preserves
phase; unknown contract data remains blank. Owner notes not next action.

Native verification: pure UI/bridge tests run without database deps.
Run tests/owner_registry_domain_replay.py with the two exact domain source
roots and approved Python3.15.3 TA environment for synthetic SQLite and AWM
MemoryRepository replay only. It tests explicit prepare, separate exact ACK,
same-session injected consumer, rollback of failed intent, history and org
isolation; does not claim joint durable PG proof. A44 independently verifies
actual isolated PostgreSQL joint transaction, not production.

Future release requires source/manifest and route scope approval, review of
deployed TA migration129 and AWM schema on the real database separately,
read-only owner-auth actual inventory/import reconciliation, owner-approved
migration/role/release sequence and rollback. Keep H8 data/read-only routes,
Tailscale 9446 loopback and AWM child unchanged; no new public endpoint, no
Funnel, no direct frontend DB. New registry service only when explicit
verified owner mapping and role/context are mounted. After approved cutover,
owner may create/edit intended row; verify persistence and exact handoff.

An optional after_contract_commit(binding) publisher is called by the bridge
only after the domain command returned and its outer transaction context has
exited successfully (manual contract writes or explicit preparation). It must
open a fresh authorized committed read context; it is not passed the writer
Session or transaction. PUBLISHED/REFRESHED/UNCHANGED are success. Any other
known state or exception is an explicit "saved in DB, AWM projection not
confirmed" notice on the next registry GET, never rollback/retry the domain
mutation. Stale/failed publication is separate from authoritative DB truth.
The publisher remains absent by default; no live paths or credentials.
