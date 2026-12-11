import unittest
from unittest.mock import patch
from calculations_v3 import select_tool,calc
from platform_v3 import model_doc,answer,context_for
class V3Tests(unittest.TestCase):
 def test_route(self):
  self.assertEqual(select_tool("What caused revenue changes?"),"rag")
  self.assertEqual(select_tool("Among operations, investing and financing, which generated most cash flow?"),"cashflow_compare")
 def test_metadata(self):
  doc,method,_=model_doc("What were Amazon's sales in FY2019?",["AMAZON_2019_10K","AMAZON_2018_10K"],"unused")
  self.assertEqual(doc,"AMAZON_2019_10K")
  self.assertEqual(method,"metadata_deterministic")
 def test_cashflow_variants(self):
  p={"doc":"A_2023_10K","page":0,"text":"Consolidated Statements of Cash Flows\n2023 2022\nCash provided (used) by operations 5841 5188\nCash provided (used) by investing activities 564 (1524)\nCash provided (used) by financing activities (7447) (4836)"}
  r=calc("Among operations, investing and financing, which generated most cash flow?",[p],p["doc"])
  self.assertEqual(r["answer"],"Operating activities")
  self.assertEqual(r["values"]["financing"],-7447)
 def test_quick_ratio_two_years(self):
  p={"doc":"A_2023_10K","page":0,"text":"Consolidated Balance Sheets\n2023 2022\nRaw materials and supplies 10 12\nWork in process and finished goods 20 22\nTotal current assets 120 110\nTotal current liabilities 100 100"}
  r=calc("Has the quick ratio improved between FY2023 and FY2022?",[p],p["doc"])
  self.assertIn("improved",r["answer"]);self.assertAlmostEqual(r["ratios"]["2023"],.9)
 def test_source_gate(self):
  p={"doc":"A_2023_10K","page":0,"text":"Revenue was 120."}
  with patch("platform_v3.completion",return_value=('{"source":1,"answer":"120"}',30)):
   r=answer("Revenue?",[p],"unused");self.assertEqual(r["source"]["page"],1)
  with patch("platform_v3.completion",return_value=('{"source":9,"answer":"999"}',30)):
   r=answer("Revenue?",[p],"unused");self.assertEqual(r["status"],"abstain")
 def test_v3_api(self):
  from fastapi.testclient import TestClient
  from api_v3 import app
  class Fake:
   def query(self,q):return {"answer":"INSUFFICIENT_EVIDENCE","status":"abstain"}
  with patch("api_v3.engine",return_value=Fake()):
   r=TestClient(app).post("/query",json={"question":"What is revenue?"})
   self.assertEqual(r.status_code,200);self.assertEqual(r.json()["status"],"abstain")
