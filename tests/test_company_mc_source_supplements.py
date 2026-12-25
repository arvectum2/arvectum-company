"""Fictitious supplemental source observations only."""
import copy
import unittest
from tools.company_mc_source_supplements import (
    METRICS, PUBLIC_REMOTE as REMOTE, ISOLATED, project_source_supplements as fn,
)


class SupplementTests(unittest.TestCase):
    def setUp(self):
        self.registry = {"a": "A", "b": "B", "c": "C", "d": "D"}
        def row(pid,sid,scope,rev,counts):
            return dict(project_id=pid,source_id=sid,source_scope=scope,
                        source_commit=rev*40,source_report_sha256="f"*64,
                        counts=dict(zip(METRICS,counts)))
        self.rows = [row("a","owner/repo-a",REMOTE,"a",(1,3,2,0)),
                     row("b","owner/repo-b",REMOTE,"b",(1,0,None,0)),
                     row("c","repo-c",ISOLATED,"c",(None,8,8,1))]
        self.totals = {
            REMOTE:dict(observed_projects=2,counts=dict(zip(METRICS,(2,3,2,0))),
                        known_observations=dict(zip(METRICS,(2,2,1,2)))),
            ISOLATED:dict(observed_projects=1,counts=dict(zip(METRICS,(None,8,8,1))),
                          known_observations=dict(zip(METRICS,(0,1,1,1))))}
    def run_projection(self, **changes):
        return fn(**(dict(registry=self.registry,observations=self.rows,
                         expected_totals=self.totals)|changes))
    def reject_row(self,index,change):
        rows=copy.deepcopy(self.rows)
        change(rows[index])
        with self.assertRaises(ValueError):self.run_projection(observations=rows)

    def test_separate_scope_observations_and_unknown(self):
        out=self.run_projection()
        self.assertEqual(out["summary"],self.totals)
        self.assertEqual(out["cards"][3]["supplements"],[])
        self.assertEqual(out["cards"][1]["supplements"][0]["counts"]["open_markers"],0)
        self.assertIsNone(out["cards"][1]["supplements"][0]["counts"]["literal_definition_ids"])
        self.assertFalse(out["local_counts_modified"])
        self.assertFalse(out["actual_acceptance_verified"])
        self.assertFalse(out["complete_company_coverage"])
        self.assertFalse(out["remote_current_verified"])
        self.assertNotIn("combined",out["summary"])

    def test_deterministic_no_input_mutation(self):
        before=copy.deepcopy(self.rows)
        out=self.run_projection()
        self.assertEqual(out,self.run_projection(observations=self.rows[::-1]))
        out["cards"][0]["supplements"][0]["counts"]["open_markers"]=99
        self.assertEqual(self.rows,before)

    def test_duplicate_scope_and_pin(self):
        with self.assertRaises(ValueError):
            self.run_projection(observations=self.rows+[self.rows[0]])
        self.reject_row(1,lambda r:r.update(project_id="a"))
        self.reject_row(2,lambda r:r.update(source_id="owner/repo-a",source_commit="a"*40))

    def test_same_source_cannot_be_attributed_twice(self):
        self.reject_row(1,lambda r:r.update(source_id="owner/repo-a"))

    def test_identity_scope_pins(self):
        self.reject_row(1,lambda r:r.update(project_id="unknown"))
        self.reject_row(1,lambda r:r.update(source_scope="canonical"))
        self.reject_row(1,lambda r:r.update(source_scope=[]))
        self.reject_row(1,lambda r:r.update(source_id=" repo "))
        self.reject_row(1,lambda r:r.update(source_commit="a"*39))
        self.reject_row(1,lambda r:r.update(source_report_sha256="f"*63))
        self.reject_row(1,lambda r:r.update(source_commit="G"*40))

    def test_registry(self):
        for bad in ({},[],{"a":"X","b":"X"},{" a":"A"}):
            with self.assertRaises(ValueError):
                self.run_projection(registry=bad)

    def test_count_schema_types_and_no_authority_fields(self):
        for value in (True,1.0,-1,"1"):
            self.reject_row(0,lambda r:r["counts"].update(open_markers=value))
        self.reject_row(0,lambda r:r["counts"].pop("open_markers"))
        self.reject_row(0,lambda r:r["counts"].update(verified=1))
        self.reject_row(0,lambda r:r.update(actual_acceptance_verified=True))
        self.reject_row(0,lambda r:r.update(remote_current_verified=True))

    def test_totals_cannot_replace_unknown_or_mix_scope(self):
        for scope,field,value in ((ISOLATED,"native_boards",0),
                                  (REMOTE,"open_markers",11),
                                  (REMOTE,"literal_definition_ids",2.0),
                                  (REMOTE,"unparsed_marker_rows",False)):
            bad=copy.deepcopy(self.totals)
            bad[scope]["counts"][field]=value
            with self.assertRaises(ValueError):
                self.run_projection(expected_totals=bad)
        bad=copy.deepcopy(self.totals)
        bad[REMOTE]["known_observations"]["literal_definition_ids"]=2
        with self.assertRaises(ValueError):self.run_projection(expected_totals=bad)

    def test_no_observations_null_metrics(self):
        blank={s:dict(observed_projects=0,counts=dict.fromkeys(METRICS),
                      known_observations=dict.fromkeys(METRICS,0)) for s in (REMOTE,ISOLATED)}
        out=self.run_projection(observations=[],expected_totals=blank)
        self.assertEqual(out["summary"],blank)
        self.assertTrue(all(not r["supplements"] for r in out["cards"]))
        bad=copy.deepcopy(blank)
        bad[REMOTE]["counts"]["open_markers"]=0
        with self.assertRaises(ValueError):
            self.run_projection(observations=[],expected_totals=bad)

    def test_same_project_distinct_scopes_keep_counts_separate(self):
        rows=copy.deepcopy(self.rows)
        rows[2].update(project_id="a",source_id="owner/repo-a")
        out=self.run_projection(observations=rows)
        self.assertEqual(len(out["cards"][0]["supplements"]),2)
        self.assertEqual(out["summary"],self.totals)

    def test_public_repo_case_normalization_and_same_revision_alias(self):
        rows=copy.deepcopy(self.rows)
        rows[0]["source_id"]="Owner/REPO-A"
        expected=self.run_projection()
        self.assertEqual(self.run_projection(observations=rows),expected)
        # Across two distinct project IDs, the exact same repository + revision
        # is one pin, not two observations; even with case aliases.
        rows[1].update(source_id="OWNER/repo-a",source_commit="a"*40)
        with self.assertRaises(ValueError):self.run_projection(observations=rows)

    def test_public_repo_case_alias_different_revision_not_two_projects(self):
        self.reject_row(1,lambda r:r.update(source_id="OWNER/REPO-A"))

    def test_public_source_noncanonical_formats_and_isolated_opaque(self):
        for value in ("owner/repo-a.git","https://github.com/owner/repo-a",
                      "owner/repo-a/","owner/..","owner/.","owner",
                      "owner/répô","/owner/repo-a","owner//repo-a"):
            self.reject_row(0,lambda r:r.update(source_id=value))
        rows=copy.deepcopy(self.rows)
        rows[2]["source_id"]="Opaque/CaseSensitive/Local"
        out=self.run_projection(observations=rows)
        self.assertEqual(out["cards"][2]["supplements"][0]["source_id"],
                         "Opaque/CaseSensitive/Local")
