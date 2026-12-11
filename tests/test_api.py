import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from financial_rag import Index
from api import app
class APITest(unittest.TestCase):
    def test_formula_route(self):
        p={"doc":"demo","page":0,"text":"Consolidated Balance Sheets\nCash and cash equivalents 50 40\nShort-term investments 10 8\nAccounts receivable, net 25 22\nReceivables from related parties 5 4\nTotal current liabilities 60 55"}
        with patch("api.index",return_value=Index([p])):
            c=TestClient(app)
            r=c.post("/agent",json={"question":"What is the quick ratio?","document":"demo"})
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.json()["route"],"deterministic_financial_formula")
            self.assertEqual(r.json()["value"],1.5)
            self.assertEqual(c.post("/calculate",json={"expression":"__import__('os')"}).status_code,400)
