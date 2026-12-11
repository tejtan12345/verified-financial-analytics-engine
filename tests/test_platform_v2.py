import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from platform_v2 import Quantity,quantity,arithmetic,metadata,enriched_chunks,Cache,citation_gate,reformulate
from api_v2 import app
class PlatformTests(unittest.TestCase):
 def test_negative_and_scale(self):
  x=quantity(-1.24,"amount in USD millions","net_income")
  self.assertEqual(x["unit_multiplier"],1000000);self.assertTrue(x["is_negative"]);self.assertEqual(x["currency"],"USD")
 def test_ratio_delta(self):
  self.assertAlmostEqual(arithmetic("percent_change",[120,100]),20);self.assertEqual(arithmetic("delta",[100,120]),-20)
  with self.assertRaises(ZeroDivisionError):arithmetic("ratio",[1,0])
 def test_metadata_chunk(self):
  c=enriched_chunks([{"doc":"AMAZON_2019_10K","page":2,"text":"CONSOLIDATED BALANCE SHEETS\nAssets 100"}])[0]
  self.assertIn("AMAZON | FY2019",c["text"]);self.assertIn("BALANCE SHEETS",c["text"])
 def test_cache(self):
  with tempfile.TemporaryDirectory() as d:
   c=Cache(Path(d)/"cache.sqlite");self.assertIsNone(c.get("key"));c.put("key",{"value":7});self.assertEqual(c.get("key")["value"],7)
 def test_citations_and_retry(self):
  self.assertTrue(citation_gate("Revenue $10 [1]",2));self.assertFalse(citation_gate("Revenue $10 [3]",2));self.assertFalse(citation_gate("INSUFFICIENT_EVIDENCE",2))
  self.assertIn("net earnings",reformulate("net income"))
 def test_api(self):
  class Fake:
   def query(self,q):return {"answer":"INSUFFICIENT_EVIDENCE","status":"abstain","timing_ms":{"routing_ms":2}}
  with patch("api_v2.engine",return_value=Fake()):
   r=TestClient(app).post("/query",json={"question":"What is revenue?"});self.assertEqual(r.status_code,200);self.assertEqual(r.json()["status"],"abstain")
 def test_one_retry_recovers_cited_answer(self):
  from platform_v2 import Engine
  p={"doc":"A_2022_10K","page":0,"text":"Annual filing revenue 10","content":"Annual filing revenue 10"}
  with tempfile.TemporaryDirectory() as d:
   e=Engine([p],None,None,Cache(Path(d)/"cache.sqlite"),"local")
   with patch.object(e,"index"),patch.object(e,"retrieve",side_effect=[([p],-4),([p],2)]) as retr,patch("platform_v2.route_model",return_value={"document":p["doc"],"metric":"rag"}),patch("platform_v2.grounded_answer",return_value=("Revenue was 10 [1]",3)) as gen:
    result=e.query("What is revenue?")
    self.assertEqual(result["attempts"],2);self.assertEqual(result["status"],"cited_unverified");self.assertEqual(retr.call_count,2);self.assertEqual(gen.call_count,1)
 def test_one_retry_then_abstain(self):
  from platform_v2 import Engine
  p={"doc":"A_2022_10K","page":0,"text":"Annual filing","content":"Annual filing"}
  with tempfile.TemporaryDirectory() as d:
   e=Engine([p],None,None,Cache(Path(d)/"cache.sqlite"),"local")
   with patch.object(e,"index"),patch.object(e,"retrieve",return_value=([p],2)) as retr,patch("platform_v2.route_model",return_value={"document":p["doc"],"metric":"rag"}),patch("platform_v2.grounded_answer",return_value=("unsupported claim [99]",3)):
    result=e.query("What is revenue?")
    self.assertEqual(result["status"],"abstain");self.assertEqual(retr.call_count,2)
 def test_deterministic_formula_endpoint(self):
  client=TestClient(app)
  operands=[quantity(120,"USD millions","net_income"),quantity(100,"USD millions","net_income")]
  r=client.post("/calculate",json={"operation":"percent_change","operands":operands})
  self.assertEqual(r.status_code,200);self.assertEqual(r.json()["value"],20);self.assertEqual(r.json()["unit"],"percent")
  r=client.post("/calculate",json={"operation":"delta","operands":operands})
  self.assertEqual(r.json()["value"],20000000)
