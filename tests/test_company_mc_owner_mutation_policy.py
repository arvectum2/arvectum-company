"""Synthetic presentation contract; optional feature remains unmounted."""
from dataclasses import replace
from datetime import datetime,timezone
from uuid import UUID
import unittest
from tools import company_mc_owner_mutation_policy as P
from tools import company_mc_owner_registry as R
from tools import company_mc_owner_analysis as A
NOW=datetime(2026,12,28,12,tzinfo=timezone.utc)
def fixture(kind="FILL_MISSING",before=2,after=3,current=3,entity="tender",replay=False):
    ids=[str(UUID(int=i+1)) for i in range(after-before)]
    analysis=entity=="analysis"
    op="tender_create_append_only" if kind=="CREATE" else "tender_analysis_add_unknown" if analysis else "tender_add_missing"
    fields=[{"field_id":"fixture.field"+str(i),"item_id":None} for i in range(max(1,after-before))] if analysis else ["notes"]
    tender={"deal_id":"fixture-deal","organization_id":"arvectum","revision":1 if analysis else current,
            "submitted":False,"owner_decision":"UNDECIDED","owner_outcome":"PENDING","handoffs":[],"notes":"Fixture"}
    d={"stream":"analysis" if analysis else "registry","deal_id":"fixture-deal","change_kind":kind,
       "before_revision":before,"after_revision":after,"committed_revision":after,"current_revision":current,
       "committed_revision_is_current":current==after,"replayed":replay,"no_change":kind=="NO_CHANGE",
       "event_ids":ids,"event_pins":["a"*64 for _ in ids],"changed_fields":[] if kind=="NO_CHANGE" else fields,
       "preimage_backup":{"state":"NOT_REQUIRED"},"tender":tender}
    if analysis:d["analysis"]={"deal_id":"fixture-deal","analysis_revision":current}
    return {"schema":"tender.owner-chat-service/1","correlation_id":"fixture","operation":op,
            "state":"READBACK_PASS" if kind=="NO_CHANGE" else "COMMITTED_READBACK_PASS","data":d},P.AppendExpectation(
            op,"fixture","arvectum",before,None if kind=="CREATE" else "fixture-deal",
            () if kind=="CREATE" else tuple(fields))
def adapt(*args,**kw):
    raw,expected=fixture(*args,**kw)
    return P.from_domain_append_readback(raw,expected=expected)
class MutationPolicy(unittest.TestCase):
    def test_append_create_noop_and_old_replay(self):
        self.assertIn("Новая карточка создана",P.render_mutation_readback(adapt("CREATE",0,1,1)))
        h=P.render_mutation_readback(adapt(current=5,replay=True));self.assertIn("Добавлены ранее отсутствовавшие сведения",h)
        self.assertIn("более новую версию 5",h);self.assertIn("Повтор того же запроса",h);self.assertNotIn("копия",h)
        h=P.render_mutation_readback(adapt("NO_CHANGE",2,2,5,replay=True))
        self.assertIn("Новая версия и событие не создавались",h);self.assertIn("более новую версию 5",h)
        self.assertIn("Добавлены ранее",P.render_mutation_readback(adapt(before=0,after=3,current=3,entity="analysis")))
    def test_never_claim_from_unverified_or_mismatching(self):
        for patch in ({"event_ids":[]},{"event_pins":["invalid"]},{"event_ids":[{}]},
                      {"preimage_backup":{"state":"VERIFIED"}},{"committed_revision":9},
                      {"after_revision":1},{"current_revision":2},{"tender":{"deal_id":"other","revision":3}},
                      {"tender":{"deal_id":"fixture-deal","revision":True}},
                      {"stream":"analysis"},{"no_change":True},{"changed_fields":[]},
                      {"changed_fields":["owner_outcome"]},{"replayed":1},{"committed_revision_is_current":False}):
            raw,expected=fixture();raw["data"].update(patch)
            self.assertIsNone(P.from_domain_append_readback(raw,expected=expected))
        for patch in ({"state":"CONFLICT"},{"operation":"tender_update"},{"schema":"other"},{"correlation_id":"wrong"}):
            raw,expected=fixture();raw.update(patch)
            self.assertIsNone(P.from_domain_append_readback(raw,expected=expected))
        raw,expected=fixture()
        for bad in (replace(expected,organization_id="sionika"),replace(expected,deal_id="other"),replace(expected,before_revision=1),
                    replace(expected,requested_fields=("nmc_kopecks",))):
            self.assertIsNone(P.from_domain_append_readback(raw,expected=bad))
        raw,expected=fixture("NO_CHANGE",2,2,2);raw["data"]["event_ids"]=[str(UUID(int=1))]
        self.assertIsNone(P.from_domain_append_readback(raw,expected=expected))
        raw,expected=fixture("CREATE",0,1,1);raw["data"]["tender"]["submitted"]=True
        self.assertIsNone(P.from_domain_append_readback(raw,expected=expected))
        raw,expected=fixture(entity="analysis");raw["data"]["changed_fields"]=[{"field_id":"other.field","item_id":None}]
        self.assertIsNone(P.from_domain_append_readback(raw,expected=expected))
        r=adapt()
        self.assertNotIn("Добавлены",P.render_policy(P.MutationPolicyView(False,False,r),scope=(("tender","fixture-deal",3),)))
        self.assertNotIn("Добавлены",P.render_policy(P.MutationPolicyView(True,False,r),scope=(("tender","other",3),)))
    def test_replacement_exact_retained_preimage_only(self):
        p=P.PreimageReceipt("tender","fixture-deal",2,"fixture-receipt","b"*64,"VERIFIED",True)
        r=P.MutationReadback("tender","fixture-deal","REPLACE_EXISTING","COMMITTED_READBACK_PASS",2,3,3,
                            (str(UUID(int=1)),),("a"*64,),p,"VERIFIED")
        self.assertIn("Защищённая копия версии 2 подтверждена",P.render_policy(P.MutationPolicyView(True,True,r),scope=(("tender","fixture-deal",3),)))
        for bad in (None,replace(p,record_id="other"),replace(p,previous_revision=1),replace(p,state="UNAVAILABLE"),
                    replace(p,retained_payload_verified=False),replace(p,preimage_sha256="wrong")):
            h=P.render_mutation_readback(replace(r,preimage=bad))
            self.assertNotIn("копия версии 2 подтверждена",h)
        old=replace(r,preimage=None,preimage_backup_state="HISTORICAL_UNAVAILABLE",replayed=True)
        self.assertIn("Историческая защищённая копия не подтверждена",P.render_mutation_readback(old))
        self.assertNotIn("копия версии 2 подтверждена",P.render_policy(P.MutationPolicyView(True,False,r),scope=(("tender","fixture-deal",3),)))
    def test_optional_renderer_only_current_field_hints(self):
        row=R.TenderCard("fixture-deal",3,"Fixture","Known buyer")
        snap=R.RegistrySnapshot("Fixture",(row,),())
        quiet=R.render_registry(snap,b"x"*32,NOW)
        self.assertNotIn("Отсутствие прежних",quiet)
        html=R.render_registry(snap,b"x"*32,NOW,mutation_policy=P.MutationPolicyView(True,False,adapt()))
        self.assertIn("Поля возможного дополнения",html);self.assertIn("Отсутствие прежних значений ещё не подтверждено",html)
        self.assertIn("Поля, где возможна замена: Заказчик",html);self.assertIn("Добавлены ранее",html)
        self.assertIn('value="CREATE"',html);self.assertIn('value="EDIT"',html)
        self.assertNotIn("Дополнение: отсутствие прежнего значения подтверждено",html)
        spec=A.FieldSpec("domain.required","Домен","Домен","BOOLEAN",True)
        c=A.AnalysisCard("fixture-deal","Fixture","",0,())
        h=A.render_card(c,(spec,),b"x"*32,NOW,mutation_policy=P.MutationPolicyView())
        self.assertIn("ещё не подключена",h);self.assertIn("Отсутствие прежних значений ещё не подтверждено",h)
if __name__=="__main__":unittest.main()
