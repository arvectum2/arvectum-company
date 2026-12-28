"""Source-only owner form and receipt guard negatives; no real DB."""
from datetime import datetime,timezone
from urllib.parse import urlencode
from uuid import UUID
import unittest
from tools import company_mc_owner_registry as R,company_mc_owner_analysis as A
from tools.company_mc_owner_registry_bridge import tender_payload,OwnerBinding
from tools.company_mc_owner_ui_mutation_bridge import verified_owner_write,MutationReadbackUncertain
NOW=datetime(2026,12,28,13,tzinfo=timezone.utc)
KEY=b"x"*32
OWNER="a"*64
class OwnerProtectedUI(unittest.TestCase):
    def test_missing_add_only_selected_nonempty_fields(self):
        f=R.issue(KEY,"tender","ADD_MISSING","fixture-deal",2,NOW)
        values={"buyer":"Fixture","source_url":"","nmc":"150.50","notes":"","reason":""}
        parse=lambda v,enabled=True:R.parse_command(urlencode(f|v).encode(),KEY,OWNER,NOW,append_enabled=enabled)
        p=tender_payload(parse(values))
        self.assertEqual(p["operation"],"EDIT");self.assertEqual(p["edit"],{"customer_name":"Fixture","nmc_kopecks":15050})
        self.assertNotIn("source_url",p["edit"])
        for bad in ({"law":"44"},{"organization_id":"sionika"},{"nmc":"0"},{"buyer":""}):
            with self.assertRaises(R.FormError):parse(bad)
        with self.assertRaises(R.FormError):parse(values,False)
    def test_analysis_protected_token_binds_both_revisions(self):
        spec=A.FieldSpec("domain.required","Domain","Service","BOOLEAN",True)
        card=A.AnalysisCard("fixture-deal","Fixture","",1,(),registry_revision=4)
        f=A.issue(KEY,"ADD_MISSING_OVERRIDE",card,spec,None,NOW,protected=True)
        v={"reason":"Fixture","state":"KNOWN","value":"true"}
        parse=lambda raw,enabled=True:A.parse_command(urlencode(raw).encode(),KEY,OWNER,NOW,(spec,),protected=enabled)
        cmd=parse(f|v);self.assertEqual((cmd.expected_revision,cmd.expected_registry_revision,cmd.operation),(1,4,"ADD_MISSING_OVERRIDE"))
        with self.assertRaises(R.FormError):parse(f|v|{"expected_registry_revision":"5"})
        with self.assertRaises(R.FormError):parse(f|v|{"state":"UNKNOWN","value":""})
        with self.assertRaises(R.FormError):parse(f|v,False)
    def test_direct_verified_receipt_scope_and_stage_binding(self):
        binding=OwnerBinding("arvectum","fixture-owner",OWNER,"Fixture")
        eid=str(UUID(int=1));rid=str(UUID(int=2));bid=str(UUID(int=3))
        t={"deal_id":"fixture-deal","organization_id":"arvectum","revision":3}
        d={"stream":"registry","deal_id":"fixture-deal","committed_revision":3,"event_ids":[eid],"event_pins":["a"*64],
           "changed_fields":["notes"],"replayed":False}
        staged={"domain_receipt":d.copy(),"mutation_receipt_id":rid,"change_kind":"REPLACE_EXISTING","historical_replay":False,"lane":"PROTECTED","original_result":t}
        read=d|{"tender":t,"current_revision":3,"committed_revision_is_current":True,"no_change":False,
            "change_kind":"REPLACE_EXISTING","before_revision":2,"after_revision":3,
            "preimage_backup":{"state":"VERIFIED","receipt_id":bid,"sha256":"b"*64,"registry_revision":2,"analysis_revision":None}}
        verify=lambda x=read,s=staged:verified_owner_write(x,staged=s,binding=binding,record_kind="tender",operation="EDIT",expected_revision=2,deal_id="fixture-deal")
        self.assertTrue(verify().readback.preimage.retained_payload_verified)
        for patch in ({"event_pins":["c"*64]},{"preimage_backup":{"state":"VERIFIED","receipt_id":bid,"sha256":"b"*64,"registry_revision":1,"analysis_revision":None}},
                      {"tender":t|{"organization_id":"sionika"}},{"preimage_backup":{"state":"HISTORICAL_UNAVAILABLE"}},{"no_change":True}):
            with self.assertRaises(MutationReadbackUncertain):verify(read|patch)
        for patch in ({"lane":"APPEND"},{"mutation_receipt_id":None},{"historical_replay":True}):
            with self.assertRaises(MutationReadbackUncertain):verify(s=staged|patch)
if __name__=="__main__":unittest.main()
