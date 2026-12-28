import unittest
from datetime import datetime,timezone
from tools.company_mc_owner_registry import TenderCard,RegistrySnapshot,render_registry,tender_scope,tender_outcome_text

class RegistryScopeTests(unittest.TestCase):
    def test_pending_not_submission(self):
        cards=[TenderCard("a",1,"A","",decision="NO_GO"),TenderCard("b",1,"B",""),TenderCard("c",1,"C","",submitted=True),TenderCard("d",1,"D","",decision="GO"),TenderCard("e",1,"E","",decision="DEFER"),TenderCard("f",1,"F","",outcome="SECOND_PLACE",submitted=True),TenderCard("g",1,"G","",outcome="WON")]
        self.assertEqual([tender_scope(c) for c in cards],["no-go","reviewed","submitted","reviewed","reviewed","submitted","reviewed"])
        self.assertEqual(tender_outcome_text(cards[0]),"Не подавались / NO-GO")
        self.assertEqual(tender_outcome_text(cards[1]),"Рассмотрено / решение не зафиксировано")
        self.assertEqual(tender_outcome_text(cards[2]),"Ожидаем результат")
        self.assertIn("подача не зафиксирована",tender_outcome_text(cards[3]))
        self.assertEqual(tender_outcome_text(cards[4]),"Рассмотрено / отложено")
        self.assertEqual(tender_outcome_text(cards[5]),"2-е место")
        self.assertEqual(tender_outcome_text(cards[6]),"Выиграно")
        html=render_registry(RegistrySnapshot("Synthetic",tuple(cards),(),synthetic=True),b"x"*32,datetime.now(timezone.utc))
        self.assertIn("Все (7)",html);self.assertIn("Поданные (2)",html);self.assertIn("Рассмотренные без подачи (4)",html);self.assertIn("NO-GO без подачи (1)",html)
        self.assertEqual(html.count('data-scope="submitted"'),2)
        self.assertEqual(html.count('data-scope="reviewed"'),4)
        self.assertEqual(html.count('data-scope="no-go"'),1)
        self.assertEqual(html.count("Ожидаем результат"),1)
        self.assertIn('name="action" value="RECORD_SUBMITTED"',html) # existing forms retained
        self.assertNotIn('<script',html)
    def test_archived_retained(self):
        html=render_registry(RegistrySnapshot("Synthetic",(TenderCard("x",2,"Archive","",archived=True,submitted=True,outcome="LOST"),),()),b"x"*32,datetime.now(timezone.utc))
        self.assertIn("Поданные (1)",html)
        self.assertIn("Восстановить",html)
        self.assertIn("Проиграно",html)
        self.assertNotIn("Ожидаем результат",html)
