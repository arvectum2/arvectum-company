"""Synthetic report envelopes; no real labels, report directory or OS access."""
from collections import Counter
import copy
import hashlib
import json
import unittest

from tools.owner_status_watch import (
    BASELINE_BLOB, BASELINE_SHA256, BASELINE_COMMIT, OWNER,
    OS_COLLECTOR_LOCATORS, OS_COLLECTOR_REGISTRY_SHA,
)
from tools.company_mc_source_watch_summary import sanitize_source_watch_summary as sanitize

H, J = "a"*40, "b"*40
SCAN = "2026-12-25T06:15:00.123456+00:00"
ASSESS = "2026-12-25T07:15:00.654321Z"
FLAGS = ("automatic_approval", "automatic_source_repin", "canonical_status_modified",
         "organizational_authority_provided", "execution_authorized")
SIGNALS = ("changed_source_review_required", "observed_source_unchanged",
           "unscoped_repo_activity_review", "incomplete_source_evidence",
           "existing_os_collector_review_required")


def digest(report):
    return hashlib.sha256(json.dumps(report, indent=2, ensure_ascii=False,
                                     sort_keys=True).encode("utf-8") + b"\n").hexdigest()


def signal(rows):
    states = [r["state"] for r in rows]
    if "tracked_path_changed" in states:
        return SIGNALS[0]
    if "unknown" in states or "manual_source" in states:
        return SIGNALS[3]
    if "unrelated_repo_activity" in states:
        return SIGNALS[2]
    if "os_collector_owned_unverified_here" in states:
        return SIGNALS[4]
    return SIGNALS[1]


def fixture():
    locators = sorted(OS_COLLECTOR_LOCATORS)[:5]
    # Synthetic canonical repo names, with overlapping fixed delegated locators
    # supplied by the already public source contract, not current report data.
    independent = [repo for repo,_ in locators[:3]] + [f"fixture-{i}" for i in range(11)]
    heads = {repo:{"state":"public_main_observed", "head":J if i % 2 else H}
             for i,repo in enumerate(independent)}
    heads[independent[3]] = {"state":"unavailable", "reason":"synthetic unavailable"}
    refs = []
    for repo,path in locators:
        refs.append({"repo":repo, "path":path, "scope":"canonical_commit", "baseline_ref":H,
                     "head":None, "state":"os_collector_owned_unverified_here", "reason":"synthetic delegated"})
    def canonical(repo,path,changed=False):
        head = heads[repo].get("head")
        r = {"repo":repo,"path":path,"scope":"canonical_commit","baseline_ref":H,"head":head}
        if head is None:
            r.update(state="unknown",reason="synthetic unavailable")
        elif head == H:
            r["state"]="source_path_unchanged"
        elif changed:
            r.update(state="tracked_path_changed",change=[{"path":path,"previous_path":None,"status":"modified"}])
        else:
            r["state"]="unrelated_repo_activity"
        return r
    for i,repo in enumerate(independent):
        refs.append(canonical(repo,"synthetic/board.md",changed=i==1))
    for i in range(4):
        refs.append({"repo":f"manual-fixture-{i}","path":"synthetic/board.md","scope":"local_commit",
                     "baseline_ref":H[:12],"head":None,"state":"manual_source","reason":"synthetic manual"})
    refs.extend(canonical(independent[i],"synthetic/extra.md") for i in range(12))
    projects = [{"project":f"Synthetic example {i}","observations":[],"previous_business_stage":"synthetic",
                 "business_stage_updated":False,"proposed_business_status":None} for i in range(22)]
    for i,ref in enumerate(refs):
        projects[i%22]["observations"].append(ref)
    for p in projects:
        p["review_signal"] = signal(p["observations"])
    return {"schema":"arvectum.company.project-source-watch-report/1","status":"derived_candidate_review_only",
            "scanned_at":SCAN,"source_as_of":"2026-11-20","source_sha256":BASELINE_SHA256,
            "source_blob":BASELINE_BLOB,"source_commit":BASELINE_COMMIT,"repository_owner":OWNER,
            "repo_heads":heads,"projects":projects,"notes":["synthetic fixture"],
            "coverage":{"projects":22,"source_refs":35,"baseline_repos":20,"additional_repos_scanned":14,
                        "additional_refs":30,"os_collector_exact_refs_not_refetched":5,
                        "os_collector_registry_sha256":OS_COLLECTOR_REGISTRY_SHA,
                        "os_collector_freshness_verified_here":False,"repos":14,
                        "review_signals":dict(Counter(p["review_signal"] for p in projects))},
            **{k:False for k in FLAGS}}


class SourceWatchSummaryTests(unittest.TestCase):
    def check(self, d, assessed=ASSESS):
        return sanitize(d,digest(d),assessed)

    def test_exact_pr92_fields_and_conservation(self):
        d=fixture()
        r=self.check(d)
        self.assertEqual(set(r), {"schema","source_schema","scanned_at","assessed_at","source_as_of",
            "report_sha256","source_sha256","source_blob","coverage","business_stage_updated",
            "actual_acceptance_verified",*FLAGS})
        self.assertEqual(r["schema"],"company.mc.existing-source-watch-summary/1")
        self.assertEqual(r["scanned_at"],SCAN)
        self.assertEqual(r["assessed_at"],ASSESS)
        self.assertEqual(r["report_sha256"],digest(d))
        self.assertEqual(set(r["coverage"]),{"projects","source_refs","os_exact_paths_delegated","review_signals"})
        self.assertEqual((r["coverage"]["projects"],r["coverage"]["source_refs"],
                          r["coverage"]["os_exact_paths_delegated"]),(22,35,5))
        self.assertEqual(r["coverage"]["review_signals"],
                         {k:d["coverage"]["review_signals"].get(k,0) for k in SIGNALS})
        self.assertEqual(sum(r["coverage"]["review_signals"].values()),22)
        self.assertTrue(all(r[k] is False for k in FLAGS+("business_stage_updated","actual_acceptance_verified")))
        for raw in ("Synthetic example","synthetic/board.md","repo_heads","observations","notes",
                    "previous_business_stage"):
            self.assertNotIn(raw,json.dumps(r))

    def test_unknown_assessment_is_null(self):
        self.assertIsNone(self.check(fixture(),None)["assessed_at"])

    def test_digest_mismatch_and_mutated_source_rejected(self):
        d=fixture()
        with self.assertRaisesRegex(ValueError,"digest"):
            sanitize(d,"0"*64,ASSESS)
        saved=digest(d)
        d["notes"].append("changed synthetic note")
        with self.assertRaisesRegex(ValueError,"digest"):
            sanitize(d,saved,ASSESS)

    def test_pin_flags_and_schema_rejected_even_with_recomputed_digest(self):
        for key,value in [("source_sha256","0"*64),("source_blob","0"*40),
                          ("source_commit","0"*40),("source_as_of","2026-12-25"),
                          ("schema","other"),("status","verified"),("repository_owner","fixture")] + [(k,True) for k in FLAGS]:
            d=fixture();d[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):
                self.check(d)

    def test_duplicate_project_and_false_business_acceptance(self):
        for mutate in (lambda d:d["projects"][1].update(project=d["projects"][0]["project"]),
                       lambda d:d["projects"][0].update(business_stage_updated=True),
                       lambda d:d["projects"][0].update(proposed_business_status="verified")):
            d=fixture();mutate(d)
            with self.assertRaises(ValueError):
                self.check(d)

    def test_missing_or_malformed_observation_rejected(self):
        d=fixture();d["projects"][0]["observations"]=[]
        with self.assertRaises(ValueError):
            self.check(d)
        d=fixture();d["projects"][0]["observations"][0]["state"]="source_path_unchanged"
        with self.assertRaises(ValueError):
            self.check(d)
        d=fixture();d["projects"][0]["observations"][0]["state"]=[]
        with self.assertRaises(ValueError):
            self.check(d)

    def test_duplicate_project_source_or_delegated_path_rejected(self):
        d=fixture(); d["projects"][0]["observations"].append(copy.deepcopy(d["projects"][0]["observations"][0]))
        with self.assertRaisesRegex(ValueError,"duplicate"):
            self.check(d)
        d=fixture(); d["projects"][1]["observations"][0]=copy.deepcopy(d["projects"][0]["observations"][0])
        d["projects"][1]["review_signal"]=signal(d["projects"][1]["observations"])
        d["coverage"]["review_signals"]=dict(Counter(p["review_signal"] for p in d["projects"]))
        with self.assertRaises(ValueError):
            self.check(d)

    def test_signal_mismatch_and_reconciliation(self):
        d=fixture()
        p=d["projects"][0]
        p["review_signal"]=next(k for k in SIGNALS if k!=p["review_signal"])
        with self.assertRaisesRegex(ValueError,"signal"):
            self.check(d)
        for bad in ({"invented":1},{SIGNALS[0]:True},{SIGNALS[1]:22},{}):
            d=fixture();d["coverage"]["review_signals"]=bad
            with self.assertRaises(ValueError):
                self.check(d)

    def test_fixed_coverage_and_false_collector_freshness(self):
        for key,value in [("projects",23),("source_refs",36),("os_collector_exact_refs_not_refetched",4),
                          ("os_collector_freshness_verified_here",True),("additional_refs",29),
                          ("os_collector_registry_sha256","0"*64),("baseline_repos",21)]:
            d=fixture();d["coverage"][key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):
                self.check(d)

    def test_repository_head_mismatch_rejected(self):
        d=fixture()
        for p in d["projects"]:
            for r in p["observations"]:
                if r["state"]=="source_path_unchanged":
                    r["head"]=J
                    with self.assertRaisesRegex(ValueError,"head"):
                        self.check(d)
                    return
        self.fail("fixture missing source observation")

    def test_invalid_and_future_assessment_rejected(self):
        for ts in ("2026-02-30T06:15:00Z","2026-12-25T06:15:00",
                   "2026-12-25T06:15:00.1234567Z","2026-12-25T06:15:00+03:00"):
            d=fixture();d["scanned_at"]=ts
            with self.assertRaises(ValueError):
                self.check(d)
        with self.assertRaisesRegex(ValueError,"predates"):
            self.check(fixture(),"2026-12-25T06:15:00.123455Z")
        self.assertEqual(self.check(fixture(),"2026-12-25T06:15:00.123456Z")["assessed_at"],
                         "2026-12-25T06:15:00.123456Z")

    def test_no_mutation_and_order_independent_counts(self):
        d=fixture();original=copy.deepcopy(d)
        r=self.check(d)
        self.assertEqual(d,original)
        d["projects"].reverse()
        other=self.check(d)
        self.assertEqual(r["coverage"],other["coverage"])
        self.assertNotEqual(r["report_sha256"],other["report_sha256"])


if __name__ == "__main__":
    unittest.main()
