"""Cold/warm actual API check using one full filing and the live local model."""
import argparse,json,tempfile
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from financial_rag import ingest,embeddings
from rerank_experiment import reranker
from platform_v2 import Engine,Cache
from api_v2 import app
def main():
 p=argparse.ArgumentParser();p.add_argument("--data",required=True);p.add_argument("--embeddings",required=True);p.add_argument("--reranker",required=True);p.add_argument("--output",required=True);p.add_argument("--url",default="http://127.0.0.1:8092/v1");a=p.parse_args()
 pages=[p for p in ingest(a.data) if p["doc"]=="AMAZON_2019_10K"]
 with tempfile.TemporaryDirectory() as d:
  engine=Engine(pages,embeddings(a.embeddings),reranker(a.reranker),Cache(Path(d)/"cache.sqlite"),a.url)
  client=TestClient(app)
  q="What is Amazon's FY2019 net income attributable to shareholders (in USD millions)?"
  with patch("api_v2.engine",return_value=engine):
   cold=client.post("/query",json={"question":q});warm=client.post("/query",json={"question":q})
 report={"scope":"actual Amazon dev case, API test client, 2 sequential queries; warm cache includes reranking and routing","cold_http":cold.status_code,"warm_http":warm.status_code,"cold":cold.json(),"warm":warm.json()}
 Path(a.output).write_text(json.dumps(report,indent=2),encoding="utf8");print(json.dumps({k:report[k] for k in ("scope","cold_http","warm_http")},indent=2));print(cold.json()["status"],warm.json()["cache_hit"],flush=True)
if __name__=="__main__":main()
