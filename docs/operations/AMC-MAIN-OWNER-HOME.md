# AMC standalone owner entry point (source-only)

Arvectum Mission Control is the parent owner interface, not a page inside
Arvectum Web Maintenance. The Company-owned page renders the accepted
23-project source detail projection (dated snapshot), a navigation summary,
a separately configured AWM child URL, and two sibling procurement sections
for Arvectum and Sionika. Project input is the existing exact data contract;
it does not merge source layers or treat observation as acceptance.

Call `tools.company_mc_owner_home.render_amc_home(projection, awm_url,
tender_inputs=..., now=aware_datetime)`. The URL is a native, independently
approved tailnet HTTPS root supplied by the caller, not repository data.
No AWM content is embedded, scraped or proxied. No AWM service or route is
changed. Missing link is explicit and inactive.

The trusted Company renderer `company_mc_owner_tenders_view.render_tender_sections`
is a separate reviewed source component. It receives the typed inputs
`dtr_receipt`, `sibur_shortlist`, and `soap_scope`, plus the caller's clock;
the home source does not pass arbitrary HTML or assert actual procurement
coverage. No tender input renders an explicit unconfirmed status, not zero.
Present inputs require the actual separate module. Each data source has
its own timestamps; page-generation time is not data freshness.

This renderer is scriptless; serving, exact private file custody, owner
authorization, CSP response headers, absence of public exposure, and any
separate endpoint registration are the responsibility of a separately
reviewed native deployment. The helper does not establish these guarantees.

Current project detail projection is dated, not automatically regenerated.
Current AWM endpoint, its writers and authentication remain independent.
No claims of a new runtime or live publication from a source-only review.
