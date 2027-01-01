"""Shared source-count predicates preserve the existing strict value semantics."""
import unittest

from tools import company_mc_brief_projection as brief
from tools import company_mc_linked_board_expand as linked
from tools import company_mc_pilot_report as pilot
from tools import company_mc_source_supplements as supplements


class SharedProjectionPredicatesTests(unittest.TestCase):
    def test_existing_consumers_share_exact_unknown_and_count_semantics(self):
        for text in (linked._text, pilot._label, supplements._text):
            self.assertIs(text, brief._text)
            for value,want in (("a",True),("a b",True),("",False),(" a",False),
                               ("a ",False),("   ",False),(None,False),(1,False)):
                self.assertEqual(text(value),want)
        for count in (linked._count,pilot._count,supplements._count):
            self.assertIs(count,brief._count)
            for value,want in ((0,True),(4,True),(-1,False),(True,False),
                               (False,False),(0.0,False),(None,False),("0",False)):
                self.assertEqual(count(value),want)
        self.assertIs(supplements._same_count_tree,brief.exact_count_tree)
        expected={"local":{"rows":0,"missing":None},"extra":3}
        self.assertTrue(brief.exact_count_tree(expected,expected))
        for bad in ({"local":{"rows":False,"missing":None},"extra":3},
                    {"local":{"rows":0,"missing":0},"extra":3},
                    {"local":{"rows":0,"missing":None},"extra":3.0},
                    {"local":{"rows":0,"missing":None},"extra":3,"other":None},
                    {"local":{"rows":0},"extra":3}):
            self.assertFalse(brief.exact_count_tree(bad,expected))


if __name__=="__main__":
    unittest.main()
