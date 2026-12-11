"""V4 API: SQL-backed statement metrics and validated model-generated FinQA programs."""
import os,hashlib,time,json,logging,threading,re,sqlite3
from contextlib import closing
from functools import lru_cache
from pathlib import Path
from fastapi import FastAPI,HTTPException
from pydantic import BaseModel,Field
from verified_analytics import FactStore,Fact
from statement_store import metric,ALIASES
from finqa_adapter import generate
from platform_v2 import Cache
from rerank_experiment import reranker
app=FastAPI(title="Verified Financial Analytics Engine",version="4.0")
LOG=logging.getLogger("verified.analytics")
logging.basicConfig(level=logging.INFO,format="%(message)s")
guard=threading.Lock()
METRICS=sorted(set(ALIASES)|{"total_assets","working_capital_ratio","net_working_capital","quick_ratio","free_cashflow","revenue_growth","gross_margin","operating_margin","net_margin","roa","roe","asset_turnover","inventory_turnover","debt_ratio","interest_coverage","ebitda"})
class MetricRequest(BaseModel):
    document:str=Field(min_length=3,max_length=150)
    year:int=Field(ge=1900,le=2100)
    metric:str=Field(min_length=1,max_length=60)
class ReasonRequest(BaseModel):
    document:str=Field(min_length=3,max_length=150)
    question:str=Field(min_length=3,max_length=1000)
    table:list[list[str]]=Field(min_length=1,max_length=70)
    pre_text:list[str]=Field(default_factory=list,max_length=120)
    post_text:list[str]=Field(default_factory=list,max_length=120)
class QueryRequest(BaseModel):
    document:str=Field(min_length=3,max_length=150)
    year:int=Field(ge=1900,le=2100)
    question:str=Field(min_length=3,max_length=1000)
class ReadOnlyStore:
    def __init__(self,path):self.uri=Path(path).resolve().as_uri()+"?mode=ro"
    def get(self,doc):
        with closing(sqlite3.connect(self.uri,uri=True)) as c:
            c.row_factory=sqlite3.Row
            return [Fact(**dict(r)) for r in c.execute("SELECT * FROM facts WHERE doc=? ORDER BY id",(doc,))]
    def count(self):
        with closing(sqlite3.connect(self.uri,uri=True)) as c:return c.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
    def documents(self):
        with closing(sqlite3.connect(self.uri,uri=True)) as c:return [r[0] for r in c.execute("SELECT DISTINCT doc FROM facts ORDER BY doc")]

@lru_cache(maxsize=1)
def resources():
    path=Path(os.environ["STATEMENT_DB"])
    if not path.is_file():raise RuntimeError("STATEMENT_DB must be a prepared fact database")
    store=ReadOnlyStore(path)
    version=hashlib.sha256(path.read_bytes()).hexdigest()
    return store,Cache(os.getenv("ANALYTICS_CACHE","analytics-cache.sqlite")),version
@lru_cache(maxsize=1)
def text_ranker():
    return reranker(os.environ["RERANKER_DIR"]) if os.getenv("RERANKER_DIR") else None
def emit(result,start,event):
    result["latency_ms"]=round((time.perf_counter()-start)*1000,3)
    LOG.info(json.dumps({"event":event,"status":result.get("status"),"latency_ms":result["latency_ms"],"cache_hit":result.get("cache_hit",False),"document":result.get("document")}))
    return result
def run_metric(req):
    t=time.perf_counter();store,cache,version=resources()
    if req.metric not in METRICS:raise HTTPException(400,"Unsupported metric")
    if req.document not in store.documents():raise HTTPException(404,"Unknown document")
    key=hashlib.sha256(json.dumps([version,req.document,req.year,req.metric]).encode()).hexdigest()
    old=cache.get(key)
    if old:return emit({**old,"cache_hit":True},t,"metric")
    try:
        result={"status":"calculated","document":req.document,**metric(store,req.document,req.year,req.metric)}
        cache.put(key,result)
        return emit({**result,"cache_hit":False},t,"metric")
    except (ValueError,ZeroDivisionError,OverflowError) as e:return emit({"status":"abstain","document":req.document,"reason":str(e),"cache_hit":False},t,"metric")
def classify(question):
    # Narrow deterministic routing, explicit unsupported outcome.
    q=question.lower();rules=[
      ("net_working_capital",r"net working capital"),("working_capital_ratio",r"working capital ratio|current ratio"),("free_cashflow",r"free cash flow|\bfcf\b"),("quick_ratio",r"quick ratio"),
      ("revenue_growth",r"revenue growth|change in revenue|revenue change"),("gross_margin",r"gross margin"),("operating_margin",r"operating margin"),("net_margin",r"net margin|net profit margin"),
      ("roa",r"return on assets|\broa\b"),("roe",r"return on equity|\broe\b"),("asset_turnover",r"asset turnover"),("inventory_turnover",r"inventory turnover"),("interest_coverage",r"interest coverage"),("debt_ratio",r"debt ratio"),("ebitda",r"\bebitda\b"),("capital_expenditure",r"capital expenditure|\bcapex\b"),("net_income",r"net income|net earnings"),("operating_cashflow",r"operating cash flow|cash flow from operating"),("total_assets",r"total assets"),("current_assets",r"current assets"),("current_liabilities",r"current liabilities"),("revenue",r"revenue|net sales")
    ]
    matches=[name for name,p in rules if re.search(p,q)]
    return matches[0] if matches else None
@app.get("/health")
def health():return {"status":"ok"}
@app.get("/documents")
def documents():
    store,_,_=resources()
    return {"documents":store.documents(),"facts":store.count()}
@app.get("/metrics")
def metrics():return {"metrics":METRICS}
@app.post("/metric")
def metric_endpoint(req:MetricRequest):return run_metric(req)
@app.post("/query")
def query(req:QueryRequest):
    name=classify(req.question)
    if not name:return {"status":"abstain","reason":"Unsupported or ambiguous metric; use /metrics"}
    return run_metric(MetricRequest(document=req.document,year=req.year,metric=name))
@app.post("/reason")
def reason(req:ReasonRequest):
    if any(len(r)>30 for r in req.table) or sum(len(c) for r in req.table for c in r)+sum(map(len,req.pre_text+req.post_text))>20000:raise HTTPException(400,"Input too large")
    if any(len(r)!=len(req.table[0]) for r in req.table):raise HTTPException(400,"Ragged table")
    t=time.perf_counter();item={"id":req.document,"question":req.question,"table":req.table,"pre_text":req.pre_text,"post_text":req.post_text}
    with guard:result=generate(item,os.getenv("MODEL_URL","http://127.0.0.1:8094/v1"),text_ranker())
    return emit({**result,"document":req.document},t,"reason")

