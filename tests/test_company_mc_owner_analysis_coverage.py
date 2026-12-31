"""Synthetic coverage and readable provenance tests; no runtime or owner data."""
import unittest,re
from datetime import datetime,timezone
from dataclasses import replace
from tools import company_mc_owner_analysis as A
from tools import company_mc_owner_analysis_bridge as B
from tools.company_mc_owner_registry import FormError

NOW=datetime(2026,1,1,tzinfo=timezone.utc)
SPEC=tuple(A.FieldSpec("scope."+k,k,"Требования","TEXT",True) for k in ("direct","missing","pending","unrecorded","unreviewed","unavailable","placeholder"))
E=A.Evidence("Техническое задание",NOW.isoformat(),"fixture.pdf · p.1 · "+"f"*64,"SOURCE_DOCUMENT","f"*64,"fixture","a"*64)
UNKNOWN=A.Observation("UNKNOWN")
KNOWN=A.Observation("KNOWN","Пример", "INFERRED",NOW.isoformat(),"a"*64,(E,),verification="UNVERIFIED",review_required=True)
def item(k,value=UNKNOWN,coverage=None):
    return A.FieldValue("scope."+k,None,(value,) if value.state=="KNOWN" else (),None,value,coverage=coverage)
def card():
    proof=A.Coverage("REVIEWED_NOT_FOUND","a"*64,NOW.isoformat(),"QUALIFIED_DOCUMENT_PACKET",(E,))
    return A.AnalysisCard("fixture-coverage","Синтетическая закупка","Заказчик",1,(
      item("direct",KNOWN),item("missing",coverage=proof),item("pending",coverage=A.Coverage("REVIEW_PENDING",scope="NONE")),
      item("unreviewed",coverage=A.Coverage("NOT_REVIEWED",scope="NONE")),item("unavailable",coverage=A.Coverage("SOURCE_UNAVAILABLE",scope="EXTERNAL_SOURCE_REQUIRED")),item("unrecorded")))
class CoverageTests(unittest.TestCase):
    def test_summary_and_independent_filter(self):
        h=A.render_card(card(),SPEC,b"x"*32,NOW,synthetic=True)
        self.assertIn("Учтено полей анализа: 6",h);self.assertIn("Дополнительные пустые поля для заполнения: 1",h);self.assertIn("не учитывается",h)
        for phrase in ("Известно: 1","Не установлено: 5","В проверенной документации не найдено: 1","Проверка не зафиксирована: 1","Ещё не проверено: 1","Источник недоступен: 1","Проверка ожидается: 1"):self.assertIn(phrase,h)
        f=A.render_card(card(),SPEC,b"x"*32,NOW,view="REVIEWED_NOT_FOUND")
        self.assertEqual(f.count('<div class="field">'),1);self.assertIn("Проверенный комплект документов",f);self.assertIn("fixture.pdf",f)
        self.assertEqual(A.parse_query("deal_id=fixture-coverage&view=REVIEWED_NOT_FOUND",SPEC),A.CardView("fixture-coverage","REVIEWED_NOT_FOUND"))
        self.assertEqual(A.parse_query("deal_id=fixture-coverage",SPEC),"fixture-coverage")
        with self.assertRaises(FormError):A.parse_query("deal_id=fixture-coverage&view=untrusted",SPEC)
    def test_legacy_unknown_never_infers_review(self):
        h=A.render_card(card(),SPEC,b"x"*32,NOW,view="UNRECORDED")
        self.assertEqual(h.count('<div class="field">'),1);self.assertNotIn("Дополнительное поле для заполнения",h)
        self.assertIn("Проверка не зафиксирована",A.cell(SPEC[1],UNKNOWN))
        self.assertNotIn("В проверенной документации не найдено",A.cell(SPEC[1],UNKNOWN))
        with self.assertRaises(FormError):A.validate_coverage(A.Coverage("REVIEWED_NOT_FOUND"))
        with self.assertRaises(FormError):A.validate_coverage(A.Coverage("REVIEWED_NOT_FOUND","a"*64,NOW.isoformat(),"EXTERNAL_SOURCE_REQUIRED",(E,)))
    def test_source_visible_plain_and_technical_collapsed(self):
        x=A.cell(SPEC[0],KNOWN)
        self.assertIn("Сведения со ссылкой на документ",x);self.assertNotIn("Вывод по документам",x);self.assertIn("tag-review",x);self.assertNotIn("tag-known",x);self.assertNotIn(NOW.isoformat(),x);self.assertNotIn("a"*64,x)
        h=A.render_card(card(),SPEC,b"x"*32,NOW,view="KNOWN")
        self.assertIn("<details><summary>Документы и основания (1)",h);self.assertIn(NOW.isoformat(),h);self.assertIn("a"*64,h)
        u=replace(KNOWN,origin="DECLARED",verification="VERIFIED",review_required=False)
        self.assertIn("Сведения со ссылкой на документ · сверено",A.cell(SPEC[0],u))
    def test_controlled_global_query(self):
        raw="field0=scope.missing&op0=coverage&value0=REVIEWED_NOT_FOUND"
        with self.assertRaises(FormError):A.parse_query(raw,SPEC)
        q=A.parse_query(raw,SPEC,coverage_enabled=True);self.assertEqual(q.predicates[0].operator,"coverage");self.assertEqual(B.OP["coverage"],"COVERAGE")
        for suffix in ("&inferred0=1","&unit0=days"):
            with self.assertRaises(FormError):A.parse_query(raw+suffix,SPEC,coverage_enabled=True)
        self.assertNotIn('value="coverage"',A.filter_form(q,A.specs_map(SPEC)))
        self.assertIn('value="coverage"',A.filter_form(q,A.specs_map(SPEC),coverage_enabled=True))
    def test_executive_summary_no_inferred_economics_or_lifecycle(self):
        specs=(A.FieldSpec("economics.nmc","НМЦ","Экономика","MONEY"),
          A.FieldSpec("economics.offer","Предложение","Экономика","MONEY"),
          A.FieldSpec("economics.profit_estimate","Прибыль","Экономика","MONEY"),
          A.FieldSpec("decision.owner_decision","Решение","Решение","ENUM",options=(("UNDECIDED","Не принято"),)),
          A.FieldSpec("decision.ai_recommendation","Рекомендация","Решение","ENUM",options=(("REVIEW","Рассмотреть"),)),
          A.FieldSpec("decision.submitted","Подача","Решение","BOOLEAN"),
          A.FieldSpec("risk_item.description","Риск","Риски","TEXT",repeatable=True))
        n=A.Observation("KNOWN",{"minor":6000000,"currency":"RUB"},"OWNER")
        d=A.Observation("KNOWN","UNDECIDED","OWNER")
        f=A.Observation("KNOWN",False,"OWNER")
        fields=(A.FieldValue("economics.nmc",None,(),None,n),A.FieldValue("decision.owner_decision",None,(),None,d),A.FieldValue("decision.submitted",None,(),None,f))
        h=A.render_card(A.AnalysisCard("fixture-exec","Fixture","",0,fields),specs,b"x"*32,NOW)
        top=h.split('<section class="card"><h2>Кратко о закупке</h2>',1)[1].split("</section>",1)[0]
        self.assertIn("60000.00 RUB",top);self.assertIn("Не принято",top);self.assertIn("Расчёт не зафиксирован",top)
        self.assertIn("Рекомендация (не решение владельца)",top);self.assertIn("Это не означает отсутствие рисков",top)
        self.assertNotIn('0.00 RUB',top.replace('60000.00 RUB',''));self.assertNotIn('REQUEST_AWM_PREPARE',top)

    def test_executive_summary_distinguishes_unknown_review_scope_and_verification(self):
        ids=("scope.cms","delivery.mode","scope.period_end","economics.direct_cost",
             "decision.next_action","economics.recommended_offer","economics.payment_days",
             "economics.advance","economics.application_security","economics.performance_security",
             "backup.required","decision.profile_match","decision.risk_level")
        specs=tuple(A.FieldSpec(fid,fid,"Условия","TEXT",True) for fid in ids)
        proof=A.Coverage("REVIEWED_NOT_FOUND","a"*64,NOW.isoformat(),"QUALIFIED_DOCUMENT_PACKET",(E,))
        found=replace(proof,state="REVIEWED_FOUND")
        direct=A.Provenance("DIRECT_DOCUMENT_STATEMENT","BOUND","UNVERIFIED","UNRECORDED")
        checked=replace(KNOWN,origin="DECLARED",verification="VERIFIED",review_required=False)
        unchecked=replace(checked,review_required=True)
        pending=A.Coverage("REVIEW_PENDING",scope="NONE")
        condition=replace(proof,state="QUALIFIED_CONDITION_FOUND",condition_summary="Сумма определяется в договоре")
        def field(fid,o=UNKNOWN,c=None,p=None):
            return A.FieldValue(fid,None,(),None,o,coverage=c,provenance=p)
        fields=(field(ids[0],c=proof),field(ids[1],c=A.Coverage("NOT_REVIEWED")),
            field(ids[2]),field(ids[3],c=A.Coverage("SOURCE_UNAVAILABLE",scope="EXTERNAL_SOURCE_REQUIRED")),
            field(ids[4],c=pending),field(ids[6],c=condition),field(ids[7],checked,found,direct),
            field(ids[8],unchecked,found,direct),field(ids[9],A.Observation("CONFLICT")),
            field(ids[10],A.Observation("NOT_APPLICABLE")),field(ids[11],A.Observation("KNOWN","Подходит","OWNER")),field(ids[12]))
        h=A.render_card(A.AnalysisCard("fixture-exec-coverage","Fixture","",0,fields),specs,b"x"*32,NOW)
        top=h.split('<section class="card"><h2>Кратко о закупке</h2>',1)[1].split("</section>",1)[0]
        def row(label):
            return top.split("<dt>"+label+"</dt>",1)[1].split("</dd>",1)[0]
        self.assertIn("В проверенной документации не найдено",row("CMS"))
        self.assertIn("Ещё не проверено",row("Формат работы"))
        self.assertIn("Проверка не зафиксирована",row("Окончание работ"))
        self.assertIn("Расчёт не зафиксирован",row("Прямые расходы"))
        self.assertIn("Источник недоступен",row("Прямые расходы"))
        self.assertIn("Проверка ожидается",row("Рекомендуемый шаг"))
        self.assertIn("Проверка не зафиксирована",row("Рекомендуемая цена (расчёт)"))
        self.assertIn("Условие найдено, значение не установлено",row("Оплата, срок"))
        self.assertIn("Указано в документации · сверено",row("Аванс"))
        self.assertIn("Указано в документации",row("Обеспечение заявки"))
        self.assertNotIn("сверено",row("Обеспечение заявки"))
        self.assertIn("Противоречие",row("Обеспечение договора"))
        self.assertIn("Не применяется",row("Резервное копирование"))
        self.assertIn("Ручная запись",row("Соответствие профилю"))
        self.assertNotIn("сверено",row("Соответствие профилю"))
        self.assertNotIn(NOW.isoformat(),top);self.assertNotIn("a"*64,top)
        self.assertIn("Сумма определяется в договоре",h.split("</section>",1)[1])
        self.assertIn("Учтено полей анализа: 12",h)
        self.assertIn("Дополнительные пустые поля для заполнения: 1",h)

    def test_explicit_provenance_does_not_promote_verification(self):
        c=A.Coverage("REVIEWED_FOUND","a"*64,NOW.isoformat(),"QUALIFIED_DOCUMENT_PACKET",(E,))
        p=A.Provenance("DIRECT_DOCUMENT_STATEMENT","BOUND","UNVERIFIED","UNRECORDED")
        x=A.cell(SPEC[0],KNOWN,c,p)
        self.assertIn("Указано в документации",x);self.assertIn("tag-review",x);self.assertNotIn("tag-known",x)
        with self.assertRaises(FormError):A.cell(SPEC[0],KNOWN,None,p)
        with self.assertRaises(FormError):A.validate_provenance(replace(p,legal_current_status="VERIFIED"),c,KNOWN)
        with self.assertRaises(FormError):A.validate_coverage(replace(c,evidence=(replace(E,source_revision="b"*64),)))
        with self.assertRaises(FormError):A.validate_coverage(replace(c,evidence=(E,E)))
        with self.assertRaises(FormError):A.validate_card(replace(card(),fields=(replace(item("missing"),coverage=c),)),A.specs_map(SPEC))

    def test_owner_override_without_review_is_manual_not_independently_verified(self):
        e=A.Evidence("Отметка",NOW.isoformat(),"fixture-owner","OWNER_ATTESTATION")
        o=A.Observation("KNOWN","Отметка","OWNER",evidence=(e,),verification="UNVERIFIED",review_required=False)
        x=A.cell(SPEC[0],o)
        self.assertIn("Ручная запись",x);self.assertIn("tag-owner",x)
        self.assertNotIn("Подтверждено владельцем",x);self.assertNotIn("сверено",x);self.assertNotIn("tag-known",x)
        f=A.FieldValue("scope.direct",None,(),o,o)
        h=A.render_card(replace(card(),fields=(f,)),SPEC,b"x"*32,NOW,view="KNOWN")
        self.assertIn("Ручная запись",h);self.assertNotIn("Сведения со ссылкой на источник",h)
    def test_reviewed_na_and_condition_are_not_absence(self):
        c=A.Coverage("REVIEWED_FOUND","a"*64,NOW.isoformat(),"QUALIFIED_DOCUMENT_PACKET",(E,))
        p=A.Provenance("DIRECT_DOCUMENT_STATEMENT","BOUND","UNVERIFIED","UNRECORDED")
        na=A.Observation("NOT_APPLICABLE",origin="INFERRED")
        f=replace(item("missing",na,c),provenance=p)
        A.validate_card(replace(card(),fields=(f,)),A.specs_map(SPEC))
        self.assertIn("Не применяется",A.cell(SPEC[1],na,c,p))
        q=replace(c,state="QUALIFIED_CONDITION_FOUND")
        u=replace(item("missing",coverage=q),provenance=A.Provenance("SOURCE_LINKED_UNCLASSIFIED","BOUND","UNVERIFIED","UNRECORDED"))
        A.validate_card(replace(card(),fields=(u,)),A.specs_map(SPEC))
        h=A.render_card(replace(card(),fields=(u,)),SPEC,b"x"*32,NOW,view="QUALIFIED_CONDITION_FOUND")
        self.assertEqual(h.count('<div class="field">'),1);self.assertIn("Условие найдено, значение не установлено",h)
        with self.assertRaises(FormError):A.validate_card(replace(card(),fields=(replace(f,coverage=q),)),A.specs_map(SPEC))
        with self.assertRaises(FormError):A.validate_card(replace(card(),fields=(replace(f,coverage=replace(c,state="REVIEWED_NOT_FOUND")),)),A.specs_map(SPEC))
        h=A.render_card(card(),SPEC,b"x"*32,NOW)
        self.assertIn("расчёты и выводы: 0",h);self.assertIn("происхождение не уточнено: 1",h)
    def test_repeat_placeholder_not_counted_but_editable(self):
        specs=(A.FieldSpec("item.name","Наименование","Позиции","TEXT",True,True),
               A.FieldSpec("item.detail","Условие","Позиции","TEXT",True,True))
        f=A.FieldValue("item.name","fixture-item",(KNOWN,),None,KNOWN)
        c=A.AnalysisCard("fixture-repeat","Fixture","",1,(f,))
        all_view=A.render_card(c,specs,b"x"*32,NOW)
        self.assertIn("Учтено полей анализа: 1",all_view);self.assertIn("Дополнительные пустые поля для заполнения: 1",all_view)
        self.assertIn("Не установлено: 0",all_view);self.assertIn('name="field_id" value="item.detail"',all_view)
        unknown=A.render_card(c,specs,b"x"*32,NOW,view="UNKNOWN")
        self.assertNotIn('name="field_id" value="item.detail"',unknown);self.assertIn("Нет строк с выбранным статусом",unknown)

    def test_legacy_bound_traceability_independent_of_coverage(self):
        evidence=replace(E,locator="p.1")
        o=replace(KNOWN,evidence=(evidence,))
        p=A.Provenance("SOURCE_LINKED_UNCLASSIFIED","BOUND","UNVERIFIED","UNRECORDED")
        c=A.Coverage()
        f=replace(item("direct",o,c),provenance=p)
        A.validate_card(replace(card(),fields=(f,)),A.specs_map(SPEC))
        h=A.cell(SPEC[0],o,c,p)
        self.assertIn("Сведения со ссылкой на документ",h);self.assertNotIn("Вывод",h);self.assertNotIn("tag-known",h)
        self.assertEqual(c.state,"UNRECORDED");self.assertEqual(c.evidence,())
        for bad in (replace(evidence,source_revision="b"*64),replace(evidence,locator=None),replace(evidence,locator="../escape"),replace(evidence,artifact_sha256="bad"),replace(evidence,kind="OWNER_ATTESTATION")):
            with self.assertRaises(FormError):A.validate_provenance(p,c,replace(o,evidence=(bad,)))
        with self.assertRaises(FormError):A.validate_provenance(replace(p,state="DIRECT_DOCUMENT_STATEMENT"),c,o)
    def test_bridge_exact_coverage_shape(self):
        v={"state":"REVIEWED_NOT_FOUND","source_revision":"a"*64,"reviewed_at_utc":NOW.isoformat(),"scope":"QUALIFIED_DOCUMENT_PACKET","evidence_refs":[{"kind":"SOURCE_DOCUMENT","ref_id":"fixture","artifact_sha256":"f"*64,"locator":"p.1","source_revision":"a"*64}]}
        c=B._coverage(v);self.assertEqual(c.state,"REVIEWED_NOT_FOUND");self.assertIsNone(B._coverage(None))
        with self.assertRaises(FormError):B._coverage(v|{"untrusted":True})
    def test_condition_summary_new_shape_and_legacy(self):
        v={"state":"QUALIFIED_CONDITION_FOUND","source_revision":"a"*64,"reviewed_at_utc":NOW.isoformat(),"scope":"QUALIFIED_DOCUMENT_PACKET","evidence_refs":[{"kind":"SOURCE_DOCUMENT","ref_id":"fixture","artifact_sha256":"f"*64,"locator":"p.1","source_revision":"a"*64}]}
        plain="Допускается исправление & обходной путь; срок не указан."
        c=B._coverage(v|{"condition_summary":plain})
        self.assertEqual(c.condition_summary,plain)
        f=replace(item("missing",coverage=c),provenance=A.Provenance("SOURCE_LINKED_UNCLASSIFIED","BOUND","UNVERIFIED","UNRECORDED"))
        h=A.render_card(replace(card(),fields=(f,)),SPEC,b"x"*32,NOW,view="QUALIFIED_CONDITION_FOUND")
        self.assertIn("Условие найдено, значение не установлено",h)
        self.assertIn("Найденное условие (не значение поля): Допускается исправление &amp; обходной путь",h)
        self.assertIn("Не установлено: 1",h);self.assertIn("Известно: 0",h)
        self.assertEqual(f.effective.state,"UNKNOWN");self.assertIsNone(f.effective.value)
        legacy=B._coverage(v);self.assertIsNone(legacy.condition_summary)
        self.assertNotIn("Найденное условие (не значение поля)",A.cell(SPEC[1],UNKNOWN,legacy))
        for bad in (None,""," ","a"*513,"界"*342,"a\nb","a\tb","a\rb","a\u202eb","<script>","https://example.invalid",123):
            with self.subTest(bad=repr(bad)[:30]):
                with self.assertRaises(FormError):B._coverage(v|{"condition_summary":bad})
        for state in ("REVIEWED_NOT_FOUND","REVIEWED_FOUND","UNRECORDED","NOT_REVIEWED","REVIEW_PENDING","SOURCE_UNAVAILABLE"):
            with self.assertRaises(FormError):B._coverage(v|{"state":state,"condition_summary":plain})
        self.assertEqual(B._coverage(v|{"state":"REVIEWED_FOUND","condition_summary":None}).state,"REVIEWED_FOUND")
        self.assertIsNone(B._coverage({"state":"UNRECORDED","source_revision":None,"reviewed_at_utc":None,"scope":"NONE","evidence_refs":[],"condition_summary":None}).condition_summary)
if __name__=="__main__":unittest.main()
