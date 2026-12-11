"""Local benchmark-grade microservice; model, PDF corpus and cache configured by environment."""
import os,logging,threading
from functools import lru_cache
from fastapi import FastAPI,HTTPException
from pydantic import BaseModel,Field
from financial_rag import ingest,embeddings
from rerank_experiment import reranker
from platform_v2 import Engine,Cache,Quantity,arithmetic
logging.basicConfig(level=logging.INFO,format="%(message)s")
app=FastAPI(title="Financial Intelligence v2")
guard=threading.Lock()
class Query(BaseModel):
    question:str=Field(min_length=3,max_length=1500)
@lru_cache(maxsize=1)
def engine():
    return Engine(ingest(os.environ["FINANCE_PDFS"]),embeddings(os.environ["MINILM_DIR"]),reranker(os.environ["RERANKER_DIR"]),Cache(os.getenv("QUERY_CACHE","query-cache.sqlite")),os.getenv("MODEL_URL","http://127.0.0.1:8092/v1"))
@app.get("/health")
def health():return {"status":"ok"}
@app.post("/query")
def query(req:Query):
    # Serialize access to one local inference slot and lazily created indexes.
    with guard:return engine().query(req.question)

from typing import Literal
class FormulaRequest(BaseModel):
    operation:Literal["ratio","delta","percent_change","average"]
    operands:list[Quantity]=Field(min_length=1,max_length=10)
@app.post("/calculate")
def formula(req:FormulaRequest):
    # The API accepts already identified operands; it never guesses statement cells.
    if len({(x.unit,x.currency) for x in req.operands})!=1:raise HTTPException(400,"Incompatible units")
    if any(x.is_negative!=(x.value<0) for x in req.operands):raise HTTPException(400,"Inconsistent sign")
    try:
        value=arithmetic(req.operation,[x.value*x.unit_multiplier for x in req.operands])
        first=req.operands[0]
        unit="ratio" if req.operation=="ratio" else "percent" if req.operation=="percent_change" else first.unit
        currency=first.currency if unit=="USD" else ""
        return Quantity(value=value,unit_multiplier=1,currency=currency,is_negative=value<0,unit=unit)
    except (ValueError,ZeroDivisionError,OverflowError):raise HTTPException(400,"Invalid formula")
