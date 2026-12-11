"""Local operator API. Launch only with a trusted document directory."""
import os
from functools import lru_cache
from fastapi import FastAPI,HTTPException
from pydantic import BaseModel,Field
from financial_rag import ingest,embeddings,Index,answer
from tools import calculate,table_candidates
from financial_agent import plan_and_execute
from structured import financial_formula
from retrieval_experiment import expand
from numeric_metrics import route,extract
from numeric_router import choose
app=FastAPI(title="Financial Intelligence")
@lru_cache(maxsize=1)
def index():
    return Index(ingest(os.environ["FINANCE_PDFS"]),embeddings(os.environ["MINILM_DIR"]))
class Query(BaseModel):
    question:str=Field(min_length=3,max_length=1000)
    document:str|None=None
class Calculation(BaseModel):
    expression:str=Field(max_length=100)
@app.get("/documents")
def documents():
    return sorted({p["doc"] for p in index().pages})
@app.post("/search")
def search(q:Query):
    idx=index(); ids=idx.rank(q.question,q.document,"hybrid",5)
    return [{"doc":idx.pages[i]["doc"],"page":idx.pages[i]["page"]+1,"excerpt":idx.pages[i]["text"][:1200]} for i in ids]
@app.post("/ask")
def ask(q:Query):
    idx=index(); pages=[idx.pages[i] for i in idx.rank(q.question,q.document,"hybrid",3)]
    if not pages: raise HTTPException(404,"Document not found")
    result=answer(q.question,pages,os.getenv("MODEL_URL","http://127.0.0.1:8092/v1"))
    return {**result,"sources":[{"source":n,"doc":p["doc"],"page":p["page"]+1} for n,p in enumerate(pages,1)],"numeric_candidates":table_candidates(q.question,pages)}
@app.post("/calculate")
def calc(q:Calculation):
    try:return {"result":calculate(q.expression)}
    except (ValueError,SyntaxError,ZeroDivisionError,OverflowError):raise HTTPException(400,"Invalid arithmetic")

@app.post("/agent")
def run_agent(q:Query):
    idx=index()
    expected=route(q.question)
    if expected and q.document:
        decision=choose(q.question,os.getenv("MODEL_URL","http://127.0.0.1:8092/v1"))
        if decision["metric"]!=expected[0]:
            return {"answer":"ABSTAIN","status":"abstain","reason":"model route disagrees with supported tool","decision":decision}
        result=extract(q.question,[p for p in idx.pages if p["doc"]==q.document],q.document)
        if result:return {"answer":str(round(result["value"],4)),"status":"calculated","route":"numeric_metric","decision":decision,**result}
        return {"answer":"ABSTAIN","status":"abstain","decision":decision,"reason":"could not identify a supported statement row"}
    formula=financial_formula(q.question,[idx.pages[i] for i in idx.rank(expand(q.question),q.document,"bm25",10)])
    if formula: return {**formula,"route":"deterministic_financial_formula"}
    pages=[idx.pages[i] for i in idx.rank(q.question,q.document,"hybrid",3)]
    if not pages: raise HTTPException(404,"Document not found")
    result=plan_and_execute(q.question,pages,os.getenv("MODEL_URL","http://127.0.0.1:8092/v1"))
    return {**result,"sources":[{"source":n,"doc":p["doc"],"page":p["page"]+1} for n,p in enumerate(pages,1)]}


