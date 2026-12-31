import copy,unittest
from datetime import timedelta
from unittest.mock import patch
from tools import company_mc_private_canonical_summary as m
from tools.company_mc_p1_local_source_read import wire
from tests.test_company_mc_p1_local_source_read import NOW,PIN,OID,RAW

def fixture():
    policy={"lanes":[]};projects=[]
    clock=NOW.isoformat()
    for i,(label,n) in enumerate(m.SCOPE.items()):
        paths=[f"specs/{i}-{j}/tasks.md" for j in range(n)]
        policy["lanes"].append({"label":label,"repository_identity":f"repo-{i}","native_groups":[{"paths":paths}]})
        boards=[{"actual_acceptance_verified":False,"blob_oid":OID,"bytes":len(RAW),"duplicate_task_ids":0,"path":path,"raw_sha256":m.sha(RAW),"state":"OBSERVED","task_counts":{"open":1,"checked_unverified":1},"unparsed_markers":0} for path in paths]
        projects.append({"actual_acceptance_verified":False,"advertised_fetched_commit":PIN,"boards":boards,"fetch_attempts":1,"fetch_completion_at_utc":clock,"fetch_exit_code":0,"finished_at_utc":clock,"immutable_commit_verified":True,"label":label,"remote_ref":"refs/heads/main","scope_boards":n,"source_identity_state":"AUTHORIZED_PRIVATE_MAIN_FETCHED_EXACT_REF","started_at_utc":clock,"state":"OBSERVED"})
    return policy,{"schema":m.RAW_SCHEMA,"observed_at_utc":clock,"projects":projects,"provider_fetch_attempts":2,"actual_acceptance_verified":False,"working_branch_changed":False,"auth_changed":False,"public_push":False}

class PrivateCanonicalTests(unittest.TestCase):
    def project(self,p,v,now=NOW):
        raw=wire(v)
        with patch.object(m,"load_policy",return_value=p):return m.project_private_canonical(raw,m.sha(raw),b"",now)
    def test_dated_safe_projection(self):
        p,v=fixture();r=self.project(p,v);self.assertEqual(sum(x["boards"] for x in r["rows"]),31)
        self.assertNotIn(PIN.encode(),wire(r));self.assertNotIn(b"specs/",wire(r));self.assertFalse(r["actual_acceptance_verified"])
        self.assertEqual(set(m.display_freshness(r,NOW+timedelta(hours=31)).values()),{"HISTORICAL"})
        self.assertEqual(set(m.display_freshness(r,NOW).values()),{"DATED_REMOTE_OBSERVATION"})
    def test_scope_flags_and_clock_fail_closed(self):
        p,v=fixture()
        for kind in ('path','duplicate','false_authority','extra_fetch','wrong_ref','future','remote_unverified','local_change','noninteger'):
            r=copy.deepcopy(v);l=r["projects"][0]
            if kind=='path':l["boards"][0]["path"]="specs/different/tasks.md"
            elif kind=='duplicate':l["boards"][0]=l["boards"][1]
            elif kind=='false_authority':r["actual_acceptance_verified"]=True
            elif kind=='extra_fetch':r["provider_fetch_attempts"]=3
            elif kind=='wrong_ref':l["remote_ref"]="refs/heads/other"
            elif kind=='future':l["fetch_completion_at_utc"]=(NOW+timedelta(seconds=1)).isoformat()
            elif kind=='remote_unverified':l["immutable_commit_verified"]=False
            elif kind=='local_change':r["working_branch_changed"]=True
            else:l["fetch_exit_code"]=False
            with self.assertRaises(ValueError):self.project(p,r)
    def test_wrong_pin(self):
        p,v=fixture()
        with patch.object(m,"load_policy",return_value=p):
            with self.assertRaises(ValueError):m.project_private_canonical(wire(v),"0"*64,b"",NOW)
