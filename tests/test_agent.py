import unittest
from financial_agent import valid_citations,verify_operands
class AgentTests(unittest.TestCase):
    def test_citation_bounds(self):
        self.assertTrue(valid_citations([1,2],2))
        self.assertFalse(valid_citations([0,3],2))
    def test_operands(self):
        p=[{"text":"Revenue 120 million; prior year 100 million"}]
        self.assertTrue(verify_operands("(120-100)/100*100",p))
        self.assertFalse(verify_operands("120/999",p))
