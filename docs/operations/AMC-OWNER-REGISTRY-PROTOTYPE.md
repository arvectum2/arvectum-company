# AMC owner registry UI prototype

Source-only prototype of owner manual procurement and contract forms against an
injectable, organization-scoped RegistryService. The ordinary CLI does not
construct a writer: current H8/H9 deployment remains exactly read-only, and
no real database or provider profile is configured. Test fixture service is
only in tests. The production adapter must translate the typed UI command to
the independently accepted TA and AWM domain service, not raw legacy
unscoped endpoints or direct database access.

- Stable deal/contract ID and expected revision, per-form idempotency token,
  action-specific strict fields, owner identity supplied by server, no company
  authority from submitted form. Source identity fields are create-only.
- The current form allows an owner-attested submitted fact with unknown price
  or date and SECOND_PLACE or other outcome with unknown date. Notes and
  complaint status separate. Date-only values stay date-only; production
  adapter must not invent UTC clocks. Price input is exact integer kopecks.
- WON + explicit AWM preparation request produces a typed request only;
  domain service owns idempotent handoff and eligibility/applicability,
  never external submission, contract signing or monitoring activation.
- Manual contract may begin with unknown number, date, price and period;
  signing owner fact is separate from phase/activation. Archive/restore
  preserve history. Existing H8/H9 source output unaffected.
- GET /registry and POST /registry only if a service is injected. Existing
  trusted owner identity check runs before any service read/write. Exact
  owner HTTPS Origin, HMAC expiring form token bound to operation/id/revision/
  idempotency, body limits and unique fields, same-domain redirect on success.
  Only registry-specific replies allow form-action self; root CSP unchanged.
  Domain service must enforce transactional idempotency, revision and
  organization binding, status transition policy, evidence and audit.
- Synthetic tests exercise real render+request parser and forms with a
  test-only in-memory backend. No database persistence claimed yet. No real
  records in Git or preview. Exact production API, archive migration,
  permissions and end-to-end acceptance remain separate future integration.

Backend mapping refinement: TA uses explicit law 44/223/OTHER/UNKNOWN,
service kind WEB_MAINTENANCE/OTHER/UNKNOWN, immutable admitted identity or
server-generated manual ID; entered procedure number remains a reported
owner field, not verified canonical identity. Owner-input lot is only a
reported value until bound by source evidence. NMC, offer and award are
separate. The UI only offers AWM preparation where the admitted domain
projection explicitly allows it. Production adapter must independently
enforce this (checkbox is not authority).
