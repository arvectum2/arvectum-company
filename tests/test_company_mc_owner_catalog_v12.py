"""Phase2 consumer synthetic typed values; no production activation."""
import unittest
from datetime import datetime,timezone
from tools import company_mc_owner_analysis as A
from tools.company_mc_owner_registry import FormError

class V12Types(unittest.TestCase):
    def spec(self,k,kind,unit=None,editable=False):
        return A.FieldSpec(k,k,"Экономика",kind,editable,operators=("state","eq","gte","lte","between"),unit=unit)
    def test_signed_profit_and_ratios_only(self):
        p=self.spec("economics.profit_estimate","MONEY","minor_currency")
        self.assertEqual(A.typed(p,"-123.45 RUB"),{"minor":-12345,"currency":"RUB"})
        self.assertEqual(A.display(p,A.Observation("KNOWN",{"minor":-12345,"currency":"RUB"})),"-123.45 RUB")
        for k,unit in (("economics.profit_margin_pct","signed_percent_revenue"),("economics.return_on_cost_pct","signed_percent_cost")):
            s=self.spec(k,"DECIMAL",unit);self.assertEqual(A.typed(s,"-120,50"),"-120.5")
            self.assertIn("-120.5",A.display(s,A.Observation("KNOWN","-120.5")))
            self.assertEqual(A.typed(s,"-0.00"),"0")
        for s,v in ((self.spec("economics.nmc","MONEY"),"-1 RUB"),(self.spec("economics.tax_model_rate","DECIMAL","percent"),"-1"),
                    (self.spec("economics.tax_model_rate","DECIMAL","percent"),"101"),(self.spec("economics.labor_estimate_hours","DECIMAL"),"-2")):
            with self.assertRaises(FormError):A.typed(s,v)
        rank=self.spec("decision.owner_place","INTEGER","rank")
        self.assertEqual(A.typed(rank,"2"),2)
        for v in ("0","-1","1.5"):
            with self.assertRaises(FormError):A.typed(rank,v)
        self.assertFalse(A.editable(self.spec("decision.owner_place","INTEGER","rank",True)))
        self.assertFalse(A.editable(self.spec("economics.profit_estimate","MONEY",editable=True)))
    def test_new_filters_signed_and_unknown(self):
        profit=self.spec("economics.profit_estimate","MONEY","minor_currency")
        pct=self.spec("economics.profit_margin_pct","DECIMAL","signed_percent_revenue")
        place=self.spec("decision.owner_place","INTEGER","rank")
        q=A.parse_query("field0=economics.profit_estimate&op0=between&value0=-100+RUB%3B100+RUB&field1=economics.profit_margin_pct&op1=lte&value1=-1&field2=decision.owner_place&op2=state&value2=UNKNOWN",(profit,pct,place))
        self.assertEqual(q.predicates[0].value,({"minor":-10000,"currency":"RUB"},{"minor":10000,"currency":"RUB"}))
        self.assertEqual(q.predicates[1].value,"-1");self.assertEqual(q.predicates[2].value,"UNKNOWN")
    def test_explicit_unknown_repeated_and_no_auto_action(self):
        specs=(A.FieldSpec("risk_item.description","Риск","Риски","TEXT",True,True),
               A.FieldSpec("clarification_item.question","Вопрос","Уточнения","TEXT",True,True),
               self.spec("economics.profit_estimate","MONEY"))
        card=A.AnalysisCard("fixture-1","Fixture","",0,())
        h=A.render_card(card,specs,b"x"*32,datetime.now(timezone.utc))
        self.assertIn("Позиции не установлены. Это не означает их отсутствие в документации.",h);self.assertIn("ничего не отправляется автоматически",h)
        self.assertIn("не меняют решение",h);self.assertIn("Расчёт / рекомендация AI",h)
if __name__=="__main__":unittest.main()
