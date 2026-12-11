import unittest
from structured import financial_formula,values
class FormulaTests(unittest.TestCase):
    def test_quick_ratio(self):
        p={"doc":"test","page":0,"text":"Consolidated Balance Sheets\nCash and cash equivalents 50 40\nShort-term investments 10 8\nAccounts receivable, net 25 22\nReceivables from related parties 5 4\nTotal current liabilities 60 55"}
        result=financial_formula("What is the quick ratio?",[p])
        self.assertAlmostEqual(result["value"],1.5)
    def test_signed(self):
        self.assertEqual(values("(1,200)  50"),[-1200,50])
    def test_missing(self):
        self.assertIsNone(financial_formula("quick ratio",[{"doc":"x","page":0,"text":"Consolidated Balance Sheets\nCash and cash equivalents 50 40"}]))
