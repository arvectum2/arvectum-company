"""Adapter boundary tests; actual domain replay separately uses pinned native sources."""
import unittest
from tools.company_mc_owner_registry import RegistryCommand,FormError,render_registry,registry_tender_rows,parse_registry_query
from datetime import datetime,timezone
from tools.company_mc_owner_registry_bridge import OwnerBinding,OwnerRegistryBridge,tender_payload

OWNER=OwnerBinding("arvectum","fixture-owner","a"*64,"Тест")
OTHER=OwnerBinding("sionika","fixture-owner","b"*64,"Тест")
def command(op,values,entity="tender",rid="fixture-deal",rev=1,key="a"*32,owner=OWNER):
    return RegistryCommand(entity,op,rid,rev,key,values,owner.owner_identity_sha256,"2026-01-01T00:00:00+00:00")
def row(org="arvectum",handoffs=None):
    return {"organization_id":org,"source":"OWNER_REPORTED","currency":"RUB","identity":{"manual_id":"fixture"},
        "deal_id":"fixture-deal","revision":1,"title":"Тест","customer_name":None,"law":"44","service_kind":"WEB_MAINTENANCE",
        "reported_source":"Тест","reported_lot":None,"reported_procedure_id":None,"source_url":None,"nmc_kopecks":None,
        "offer_kopecks":None,"award_kopecks":None,"submitted":False,"submitted_date":None,"submitted_at_utc":None,
        "owner_decision":"UNDECIDED","owner_outcome":"WON","outcome_date":None,"outcome_at_utc":None,"archived":False,
        "handoffs":handoffs or [],"complaint_status":None,"notes":None}
def contract(deal="fixture-deal",handoff="fixture-h",org="arvectum"):
    return {"organization_id":org,"company":"arvectum","currency":"RUB","operational_admission":"NOT_INFERRED_FROM_CONTRACT_REGISTER",
        "contract_id":"fixture-c","revision":1,"title":None,"customer_name":"Тест","deal_id":deal,"handoff_event_id":handoff,"owner_outcome_revision":1,
        "contract_number":None,"contract_date":None,"contract_state":"DRAFT","amount_kopecks":None,"period_start":None,
        "period_end":None,"business_phase":"PREPARATION","owner_notes":None}
class Port:
    def __init__(self,binding,rows):self.binding=binding;self.rows=rows;self.calls=[]
    def list(self):return self.rows
    def history(self,id):return []
    def command(self,p):self.calls.append(p);return self.rows[0]

class BridgeTests(unittest.TestCase):
    def test_payload_manual_identity_reported_only_and_amounts(self):
        v={"title":"Тест","buyer":"","law":"44","source":"Со слов владельца","lot_id":"2","source_url":None,
            "reported_procedure_id":"ID","service_kind":"WEB_MAINTENANCE","nmc_kopecks":None,"complaint_status":"","notes":""}
        c=command("CREATE",v,rid=None,rev=0);p=tender_payload(c)
        self.assertEqual(p["create"]["facts"]["identity"],{"manual_id":"amc-"+"a"*32})
        self.assertEqual(p["create"]["facts"]["reported_lot"],"2");self.assertFalse(p["create"]["request_awm_prepare"])
        self.assertIsNone(p["create"]["customer_name"]);self.assertEqual(tender_payload(c),p)
        with self.assertRaises(FormError):tender_payload(command("CREATE",v|{"nmc_kopecks":0},rid=None,rev=0))
    def test_outcome_separate_request_and_no_fabricated_time(self):
        p=tender_payload(command("RECORD_OUTCOME",{"outcome":"WON","outcome_date":None,"award_kopecks":None,"reason":"Тест","attest":True}))
        self.assertNotIn("request_awm_prepare",p);self.assertNotIn("outcome_date",p["outcome"]);self.assertNotIn("outcome_at_utc",p["outcome"])
        q=tender_payload(command("REQUEST_AWM_PREPARE",{"reason":"Тест","attest":True}))
        self.assertEqual(q["operation"],"REQUEST_AWM_PREPARE");self.assertNotIn("outcome",q)
    def test_scope_and_exact_ack_only(self):
        handoff={"contract_id":"fixture-c","handoff_event_id":"fixture-h","event_kind":"AWM_PREPARE","state":"PENDING","owner_outcome_revision":1}
        t=Port(OWNER,[row(handoffs=[handoff])]);c=Port(OWNER,[contract()]);b=OwnerRegistryBridge(OWNER,t,c)
        self.assertEqual(b.snapshot().tenders[0].handoff_state,"PENDING");self.assertIsNone(b.snapshot().tenders[0].handoff_contract_id)
        handoff["state"]="ACKNOWLEDGED";self.assertEqual(b.snapshot().tenders[0].handoff_state,"CREATED")
        c.rows=[contract(handoff="wrong")];self.assertEqual(b.snapshot().tenders[0].handoff_state,"REVIEW_REQUIRED")
        c.rows=[contract()];handoff["state"]="REVOKED";self.assertEqual(b.snapshot().tenders[0].handoff_state,"REVOKED")
        with self.assertRaises(FormError):b.execute(command("ARCHIVE",{"reason":"Тест","attest":True},owner=OTHER))
        self.assertEqual(t.calls,[])
        t.rows=[row(org="sionika")]
        with self.assertRaises(FormError):b.snapshot()
        with self.assertRaises(FormError):OwnerRegistryBridge(OTHER,Port(OTHER,[]),c)
    def test_native_identity_search_and_manual_lot_never_conflated(self):
        typed=row()|{"identity":{"authority_id":"fixture-authority","namespace":"fixture-namespace","native_id":"fixture-native","lot_id":"confirmed-lot","lot_confirmed":True},
            "reported_source":None,"reported_lot":None,"source_url":"https://example.invalid/typed-notice"}
        b=OwnerRegistryBridge(OWNER,Port(OWNER,[typed]))
        v=b.snapshot().tenders[0]
        self.assertEqual((v.native_authority_id,v.native_namespace,v.native_lot_id,v.native_lot_confirmed),("fixture-authority","fixture-namespace","confirmed-lot",True))
        self.assertEqual((v.source,v.lot_id),("",""))
        for q in ("fixture-authority","confirmed-lot","fixture-native","typed-notice","fixture-deal"):
            self.assertEqual(registry_tender_rows((v,),parse_registry_query("q="+q)),(v,))
        html=render_registry(b.snapshot(),b"x"*32,datetime.now(timezone.utc))
        self.assertIn("Подтверждённая идентичность: fixture-authority / fixture-namespace · лот: confirmed-lot",html)
        typed["identity"]=typed["identity"]|{"lot_id":None}
        typed["reported_lot"]="historical-lot"
        v=b.snapshot().tenders[0]
        self.assertIsNone(v.native_lot_id);self.assertTrue(v.native_lot_confirmed);self.assertEqual(v.lot_id,"historical-lot")
        html=render_registry(b.snapshot(),b"x"*32,datetime.now(timezone.utc))
        self.assertIn("лот: без лота",html);self.assertIn("ручные отметки): не указан · historical-lot",html)
    def test_contract_scope_not_inferred_and_visible_missing(self):
        t=Port(OWNER,[]);c=Port(OWNER,[contract()]);b=OwnerRegistryBridge(OWNER,t,c)
        x=b.snapshot().contracts[0];self.assertEqual(x.title,"");self.assertIsNone(x.signed_date);self.assertEqual(x.activation_state,"UNKNOWN")
        other=OwnerRegistryBridge(OTHER,Port(OTHER,[]));self.assertFalse(other.snapshot().contract_writable)
        with self.assertRaises(FormError):other.execute(command("CREATE",{},entity="contract",owner=OTHER))

    def test_four_legacy_audits_and_link_render(self):
        class Audited(Port):
            def history(self,cid):
                rows=[{"revision":1,"operation":"LEGACY_IMPORT","created_at":None,"reason":"Fixture owner","source":"LEGACY_OWNER_FACTS"}]
                if cid=="fixture-c3":rows.append({"revision":2,"operation":"LINK_DEAL","created_at":None,"reason":"Fixture link","source":"OWNER_REPORTED_LINK"})
                return rows
        records=[contract()|{"contract_id":"fixture-c"+str(i),"revision":2 if i==3 else 1,"contract_state":"SIGNED","business_phase":"AWAIT_EXECUTION"} for i in range(4)]
        b=OwnerRegistryBridge(OWNER,Port(OWNER,[]),Audited(OWNER,records))
        h=render_registry(b.snapshot(),b"a"*32,datetime.now(timezone.utc))
        self.assertEqual(h.count("Перенос прежней записи"),4);self.assertEqual(h.count("Подтверждённая связь с закупкой"),1)
        self.assertIn("LEGACY_OWNER_FACTS",h);self.assertIn("OWNER_REPORTED_LINK",h)

    def test_projection_failure_cannot_undo_returned_command(self):
        t=Port(OWNER,[row()]);c=Port(OWNER,[contract()])
        events=[]
        def callback(binding):
            events.append(binding);raise OSError("Fixture")
        b=OwnerRegistryBridge(OWNER,t,c,callback)
        self.assertEqual(b.execute(command("EDIT",{},entity="contract")).record_id,"fixture-c")
        self.assertEqual(events,[OWNER]);self.assertEqual(b.snapshot().projection_notice,"UNAVAILABLE")
        h=render_registry(b.snapshot(),b"a"*32,datetime.now(timezone.utc))
        self.assertIn("Изменение сохранено в базе",h)
