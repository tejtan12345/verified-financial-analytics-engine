import unittest
from financial_rag import Index,evaluate_answer
from tools import calculate,table_candidates
class CoreTests(unittest.TestCase):
    def test_bm25_known_document(self):
        pages=[{"doc":"A","page":0,"text":"Revenue gross margin profit"},{"doc":"B","page":0,"text":"Revenue revenue revenue"},{"doc":"A","page":1,"text":"Board members"}]
        self.assertEqual(Index(pages).rank("revenue",doc="A",mode="bm25",k=2),[0,2])
    def test_numeric_match_not_semantic(self):
        self.assertTrue(evaluate_answer("$1,250.00 [1]","1250")["numeric_mentioned"])
        self.assertFalse(evaluate_answer("200","1250")["numeric_mentioned"])
    def test_calc(self):
        self.assertAlmostEqual(calculate("(120-100)/100*100"),20)
        with self.assertRaises(ValueError):calculate("__import__('os')")
    def test_table(self):
        result=table_candidates("revenue",[{"doc":"A","page":2,"text":"Revenue\n100\nCost\n40"}])
        self.assertEqual(result[0]["page"],3)
