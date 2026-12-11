"""V3 local query service. No third-party financial advice or hosted deployment."""
import os,threading
from functools import lru_cache
from fastapi import FastAPI
from pydantic import BaseModel,Field
from financial_rag import ingest,embeddings
from rerank_experiment import reranker
from platform_v3 import Pipeline
app=FastAPI(title="Financial Intelligence V3")
lock=threading.Lock()
class Query(BaseModel):
 question:str=Field(min_length=3,max_length=1200)
@lru_cache(maxsize=1)
def engine():
 return Pipeline(ingest(os.environ["FINANCE_PDFS"]),embeddings(os.environ["MINILM_DIR"]),reranker(os.environ["RERANKER_DIR"]),os.getenv("MODEL_URL","http://127.0.0.1:8093/v1"))
@app.get("/health")
def health():return {"status":"ok"}
@app.post("/query")
def query(q:Query):
 with lock:return engine().query(q.question)
