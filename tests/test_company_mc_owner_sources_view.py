"""Fictitious 23-identity private projection fixtures."""
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import unittest
from tools.company_mc_owner_sources_view import build_projection,render_private_document,attach_private_section

T=datetime(2026,12,27,10,15,tzinfo=timezone.utc)
STAMP="2026-12-27T09:00:00Z"
def wire(d):
    return json.dumps(d,ensure_ascii=False,sort_keys=True).encode()
def pin(b):return hashlib.sha256(b).hexdigest()


def fixture():
    labels=[f"Fixture {n}" for n in range(23)]
    ids=["review-project:"+json.dumps(n,ensure_ascii=False) for n in labels]
    cores=[dict(project_id=i,label=n) for i,n in zip(ids,labels)]
    rows=[dict(**c,source_scope="prior_pinned_native_boards_at_observed_public_remote_main",
               observed_utc=STAMP,actual_acceptance_verified=False,complete_project_coverage=False,
               counts=dict(native_boards=1,open=0,unparsed_marker_rows=0)) for c in cores[:9]]
    unknown=[dict(**c,current_counts=None,current_observation=None) for c in cores[9:]]
    results=[];summaries=[]
    for pid,n in zip(ids[:3],(1,2,38)):
        summaries.append(dict(project_id=pid,counted_paths=n,expected_prior_paths=n,paths_without_recomputed_counts=0,
                              counts=dict(open=n,unparsed_marker_rows=0)))
        results += [dict(project_id=pid,path=f"specs/{j}/tasks.md",counts=dict(open=1,unparsed_marker_rows=0),supplied_observed_utc=STAMP) for j in range(n)]
    report=dict(projection=dict(cards=cores),current_refresh=dict(primary=dict(rows=rows,unrefreshed_rows=unknown)),
                local_board_review=dict(report=dict(actual_acceptance_verified=False,complete_company_coverage=False,execution_authorized=False,
                  remote_current_verified=False,receipt_review=dict(project_scope_summaries=summaries,source_results=results))))
    public_rows=[]
    for i,c in enumerate(cores[:7]):
        n=2 if i==0 else 1
        boards=[dict(main="a"*40,repo=f"repo{i}",remote=f"example/repo{i}",
                     path=f"task{j}.md",bytes=10,sha="c"*40,sha256="d"*64,counts={"open":0},
                     unparsed_markers=0,source_scope="public_remote_main_observed",
                     actual_acceptance_verified=False,prior_primary_scope_changed=False) for j in range(n)]
        public_rows.append(dict(project_id=c["project_id"],project_label=c["label"],
                       repo=f"repo{i}",current_revision="a"*40,source_scope="public_remote_main_observed",
                       newly_observed_boards=n,prior_approved_boards=0,boards=boards,counts={"open":0},
                       actual_acceptance_verified=False,formal_primary_promoted=False))
    public=dict(schema="company.amc.current-public-native-boards-reconciliation/1",
                project_count=7,board_count=8,inventory_sha256="b"*64,
                observed_at=STAMP,projects=public_rows,approved_inventory_changed=False,
                live_integration_changed=False,raw_text_stored=False)
    public_pin=pin(wire(public))
    sup_cards=[]
    for i,c in enumerate(cores):
        opts=[]
        if i<10:
            opts=[dict(source_scope="public_remote_main_observed" if i<7 else "isolated_local_commit_not_canonical",
                       source_report_sha256=public_pin if i<7 else "b"*64,
                       project_id=c["project_id"],source_id=f"example/repo{i}",source_commit="a"*40,
                       counts=dict(native_boards=2 if i==0 else 1,open_markers=0,unparsed_marker_rows=0))]
        sup_cards.append(dict(**c,supplements=opts))
    sup=dict(schema="company.amc.private-supplement-reconciliation/1",prior_report_input_sha256=pin(wire(report)),
             primary_inventory_unchanged=True,prior_projection_unchanged=True,new_current_source_report_sha256=public_pin,as_of=STAMP,
             projection=dict(cards=sup_cards,local_counts_modified=False,actual_acceptance_verified=False,complete_company_coverage=False))
    owner=dict(schema="company.amc.private-owner-supplement-and-source-gap-reconciliation/1",
      source_pins=dict(supplemental_reconciliation=pin(wire(sup))),production_changed=False,primary_inventory_modified=False,
      complete_company_coverage=False,actual_acceptance_verified=False,execution_authorized=False,observed_at=STAMP,
      projects=[dict(**c,canonical_primary_modified=False,supplemental_scopes=s["supplements"],**(
          {"noncanonical_context":{"canonical_status":"DESIGN_BRANCH_NOT_MAIN","next_input":"secret-ref/unsafe"}} if i<5 else {})) for i,(c,s) in enumerate(zip(cores,sup_cards))],
      scope_counts=dict(existing_project_identities=23,supplemental_observations=10,noncanonical_context_rows=5,primary_promotions=0))
    return report,owner,sup,public


def build(r,o,s,public):
    s["prior_report_input_sha256"]=pin(wire(r))
    o["source_pins"]["supplemental_reconciliation"]=pin(wire(s))
    return build_projection(report_raw=wire(r),report_pin=pin(wire(r)),
        reconciliation_raw=wire(o),reconciliation_pin=pin(wire(o)),supplement_raw=wire(s),supplement_pin=pin(wire(s)),public_raw=wire(public),public_pin=pin(wire(public)),now=T)


class OwnerProjectView(unittest.TestCase):
    def test_distinct_scopes_and_no_raw_metadata(self):
        p=build(*fixture());view=render_private_document(p)
        self.assertEqual(p["projects"],23)
        self.assertIn("Первичный источник",view)
        self.assertNotIn("secret-ref",view)
        self.assertNotIn("review-project:",view)
        self.assertEqual(p["primary_promotions"],0)

    def test_reject_join_and_fake_coverage(self):
        for mutate in (lambda r,o,s:o["projects"][1].update(project_id=o["projects"][0]["project_id"]),
          lambda r,o,s:o["projects"][0].update(canonical_primary_modified=True),
          lambda r,o,s:r["current_refresh"]["primary"]["unrefreshed_rows"][0].update(current_counts={"open":0}),
          lambda r,o,s:r["local_board_review"]["report"]["receipt_review"]["source_results"][0]["counts"].update(open=2),
          lambda r,o,s:o["projects"][0]["supplemental_scopes"][0].update(counts={"open_markers":1})):
            r,o,s,public=fixture();mutate(r,o,s)
            with self.assertRaises((ValueError,KeyError)):build(r,o,s,public)

    def test_escaped_labels_and_false_header_rejected(self):
        p=build(*fixture());p["rows"][0]["label"]="<script>alert(1)</script>"
        self.assertNotIn("<script>",render_private_document(p))
        p["rows"][0]["primary"]=None
        with self.assertRaises(ValueError):render_private_document(p)

    def test_existing_html_composition_preserves_old_script_and_content(self):
        p=build(*fixture())
        old='<html><head><title>old</title></head><body><script>window.old=true</script><p>existing</p></body></html>'
        new=attach_private_section(old,p)
        self.assertIn('<script>window.old=true</script><p>existing</p>',new)
        self.assertIn('</style></head><body>',new)
        self.assertIn('<details><summary>AMC',new)
        self.assertNotIn('<details open>',new)
        with self.assertRaises(ValueError):attach_private_section(new,p)
        with self.assertRaises(ValueError):attach_private_section("<html></body>",p)

    def test_public_clock_and_receipt_are_independently_pinned(self):
        for mutation in ("null", "retime", "other", "same_count_swap", "count", "wrong_ref", "wrong_path"):
            r,o,s,public=fixture()
            if mutation=="null":
                s["new_current_source_report_sha256"]=None
                for c in s["projection"]["cards"][:7]:
                    c["supplements"][0]["source_report_sha256"]=None
            elif mutation=="retime":
                s["as_of"]="2026-12-27T10:14:00Z"
            elif mutation=="other":
                s["new_current_source_report_sha256"]="e"*64
            elif mutation=="same_count_swap":
                x,y=s["projection"]["cards"][1:3]
                x["supplements"],y["supplements"]=y["supplements"],x["supplements"]
            elif mutation=="count":
                s["projection"]["cards"][0]["supplements"][0]["counts"]["open_markers"]=9
            elif mutation=="wrong_ref":
                s["projection"]["cards"][0]["supplements"][0]["source_commit"]="f"*40
            else:
                public["projects"][0]["boards"][0]["path"]="other.md"
            for oc,sc in zip(o["projects"],s["projection"]["cards"]):
                oc["supplemental_scopes"]=sc["supplements"]
            with self.subTest(mutation=mutation),self.assertRaises(ValueError):
                build(r,o,s,public)

    def test_no_unpinned_inputs(self):
        r,o,s,public=fixture()
        with self.assertRaises(ValueError):
            build_projection(report_raw=wire(r),report_pin="0"*64,reconciliation_raw=wire(o),
                 reconciliation_pin=pin(wire(o)),supplement_raw=wire(s),supplement_pin=pin(wire(s)),public_raw=wire(public),public_pin=pin(wire(public)),now=T)

if __name__=="__main__":
    unittest.main()
