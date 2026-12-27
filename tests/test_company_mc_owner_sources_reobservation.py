import json
import unittest
from tools.company_mc_owner_sources_view import render_section
from tools.company_mc_owner_sources_reobservation import build_reobserved_projection
from tests.test_company_mc_owner_sources_view import fixture,build,wire,pin,T


def example():
    r,o,s,public=fixture();p=build(r,o,s,public)
    rows={x["label"]:x for x in p["rows"]}
    records=[]
    for n,label,other in ((7,"MAX2TG",10),(8,"Arvectum Work",11)):
        old=f"Fixture {n}"
        row=rows[old]; peer=rows[f"Fixture {other}"]
        row["primary"],peer["primary"]=peer["primary"],row["primary"]
        row["label"]=label
        sc=next(x for x in s["projection"]["cards"] if x["label"]==old)
        sc["label"]=label;pid="review-project:"+json.dumps(label,ensure_ascii=False)
        sc["project_id"]=pid;src=sc["supplements"][0]
        src["project_id"]=pid;src["source_scope"]="public_remote_main_observed"
        records.append(dict(project_id=pid,project_label=label,source_id=src["source_id"],
            source_commit=src["source_commit"],head_observed_at="2026-12-27T09:30:00Z",head_receipt_sha256="a"*64,
            board_path=f"specs/{n}/tasks.md",board_blob="b"*40,board_sha256="c"*64,board_bytes=100,
            observed_at=f"2026-12-27T09:3{n}:00Z",counts={k:src["counts"][k] for k in ("native_boards","open_markers","unparsed_marker_rows")},
            literal_definition_ids_recomputed=False,matches_prior_marker_counts=True,primary_promoted=False))
    obs=dict(schema="company.amc.existing-public-supplements-reobservation/1",prior_supplement_sha256=pin(wire(s)),
        source_scope="same_existing_public_native_board",project_count=2,board_count=2,projects=records,current_primary_modified=False,
        baseline_modified=False,delegated_roadmaps_read=False,automatic_collection_changed=False,actual_acceptance_verified=False,raw_text_retained=False)
    return p,s,obs


def build2(p,s,o):
    return build_reobserved_projection(projection_raw=wire(p),projection_pin=pin(wire(p)),
        supplement_raw=wire(s),supplement_pin=pin(wire(s)),reobservation_raw=wire(o),reobservation_pin=pin(wire(o)),now=T)


class ReobservationTests(unittest.TestCase):
    def test_dated_only_two_and_untouched_original(self):
        p,s,o=example();before=wire(p);out=build2(p,s,o)
        self.assertEqual(before,wire(p))
        self.assertEqual(out["schema"],"company.mc.owner-project-sources-view/2")
        self.assertEqual((out["recent_public_supplements"],out["historical_supplements"]),(9,1))
        self.assertIn("Отдельные публичные источники: 9 · Исторические: 1",render_section(out))
        prior={r["label"]:r for r in p["rows"]}
        for row in out["rows"]:
            if row["label"] in {"MAX2TG","Arvectum Work"}:
                src=next(x for x in o["projects"] if x["project_label"]==row["label"])
                self.assertEqual(row["supplements"][0]["at"],src["observed_at"].replace("Z","+00:00"))
                self.assertIsNone(row["primary"])
            else:self.assertEqual(row,prior[row["label"]])
        self.assertEqual(out["primary_promotions"],0)

    def test_reject_forged_scope_counts_pins_and_observed_times(self):
        for mutate in (lambda p,s,o:o.update(prior_supplement_sha256=None),
              lambda p,s,o:o["projects"][0].update(source_commit="f"*40),
              lambda p,s,o:o["projects"][0]["counts"].update(open_markers=1),
              lambda p,s,o:o["projects"][0].update(observed_at="2026-12-27T09:10:00Z"),
              lambda p,s,o:o["projects"][0].update(primary_promoted=True),
              lambda p,s,o:o["projects"][0].update(project_label="Arvectum Work"),
              lambda p,s,o:o.update(delegated_roadmaps_read=True),
              lambda p,s,o:next(x for x in p["rows"] if x["label"]=="MAX2TG")["supplements"][0].update(open=8)):
            p,s,o=example();mutate(p,s,o)
            with self.assertRaises(ValueError):build2(p,s,o)

    def test_actual_digest_required(self):
        p,s,o=example()
        with self.assertRaises(ValueError):
            build_reobserved_projection(projection_raw=wire(p),projection_pin=pin(wire(p)),
                supplement_raw=wire(s),supplement_pin=pin(wire(s)),reobservation_raw=wire(o),
                reobservation_pin="0"*64,now=T)


if __name__=="__main__":unittest.main()
