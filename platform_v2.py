"""Frozen upgrade: metadata constrained routing, enriched chunk search, verification and telemetry."""
import hashlib,json,logging,math,re,sqlite3,time,threading
from pathlib import Path
from contextlib import closing
from typing import Literal
from pydantic import BaseModel,Field
from financial_rag import Index,embeddings,ingest,tokenize,numeric_values
from numeric_metrics import route,extract
from structured import financial_formula
from retrieval_experiment import expand
from rerank_experiment import reranker
from tools import calculate
import requests

LOG=logging.getLogger("financial.query")
class Quantity(BaseModel):
    value:float=Field(allow_inf_nan=False)
    unit_multiplier:int=Field(gt=0)
    currency:str
    is_negative:bool
    unit:Literal["USD","ratio","percent","unknown"]
def quantity(value,question,metric):
    q=question.lower()
    if metric in ("quick_ratio","working_capital_ratio"):
        unit,scale,currency="ratio",1,""
    elif "percent" in q or "%" in q:
        unit,scale,currency="percent",1,""
    else:
        scale=1000000000 if "usd billions" in q else 1000 if "usd thousands" in q else 1000000 if "usd millions" in q else 1
        unit,currency=("USD","USD") if "usd" in q else ("unknown","")
    return Quantity(value=float(value),unit_multiplier=scale,currency=currency,is_negative=value<0,unit=unit).model_dump()

def arithmetic(op,values):
    """Finite pure deterministic calculations, no model-supplied code."""
    if op=="ratio" and len(values)==2:return calculate(f"{values[0]}/{values[1]}")
    if op=="delta" and len(values)==2:return calculate(f"{values[0]}-{values[1]}")
    if op=="percent_change" and len(values)==2:return calculate(f"({values[0]}-{values[1]})/{values[1]}*100")
    if op=="average" and values:return sum(values)/len(values)
    raise ValueError("unsupported operation")

def metadata(doc):
    match=re.match(r"(.+?)_(\d{4})(.*)",doc)
    return {"company":match[1],"fiscal_year":int(match[2]),"filing":doc} if match else {"company":doc,"fiscal_year":None,"filing":doc}
def title(text):
    lines=[re.sub(r"\s+"," ",l.strip()) for l in text.splitlines() if l.strip()]
    for line in lines[:30]:
        if len(line)<140 and re.search(r"statements? of |balance sheets?|income statements?|management.s discussion|risk factors|segment information|business overview|notes to|cash flows|financial condition",line,re.I):return line
    return next((l[:100] for l in lines[:12] if 5<len(l)<90 and not re.search(r"table of contents|^\d+$",l,re.I)),"Annual filing")
def enriched_chunks(pages):
    out=[]
    for p in pages:
        meta=metadata(p["doc"]); heading=title(p["text"])
        prefix=f"[{meta['company']} | FY{meta['fiscal_year']} {meta['filing'].split('_')[-1]} | {heading}] "
        words=list(re.finditer(r"\S+",p["text"]))
        for i in range(0,len(words),185):
            end=min(i+220,len(words)); content=p["text"][words[i].start():words[end-1].end()]
            out.append({**p,"text":prefix+content,"content":content,"heading":heading})
            if end==len(words):break
    return out

class Cache:
    def __init__(self,path):
        self.path=str(path);self.lock=threading.Lock()
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("CREATE TABLE IF NOT EXISTS extraction(key TEXT PRIMARY KEY, payload TEXT NOT NULL)");db.commit()
    def get(self,key):
        with self.lock,closing(sqlite3.connect(self.path)) as db:
            r=db.execute("SELECT payload FROM extraction WHERE key=?",(key,)).fetchone()
        return json.loads(r[0]) if r else None
    def put(self,key,value):
        with self.lock,closing(sqlite3.connect(self.path)) as db:
            db.execute("INSERT OR REPLACE INTO extraction VALUES (?,?)",(key,json.dumps(value)));db.commit()

def route_model(question,docs,url):
    metrics=[r[0] for r in __import__("numeric_metrics").RULES]+["quick_ratio","cashflow_compare","rag","abstain"]
    schema={"type":"object","properties":{"document":{"type":"string","enum":docs+["unknown"]},"metric":{"type":"string","enum":metrics}},"required":["document","metric"]}
    prompt="Select the exact filing for the company, period and type requested, or unknown. Choose a supported metric only if clearly requested; otherwise rag. Filing IDs: "+", ".join(docs)+"\nQuestion: "+question
    payload={"model":"local","messages":[{"role":"system","content":"Return JSON document and metric only."},{"role":"user","content":prompt}],"temperature":0,"max_tokens":80,"response_format":{"type":"json_schema","json_schema":{"name":"routing","schema":schema}}}
    try:
        r=requests.post(url+"/chat/completions",json=payload,timeout=90);r.raise_for_status();body=r.json();out=json.loads(body["choices"][0]["message"]["content"])
        if out.get("document") not in docs or out.get("metric") not in metrics:raise ValueError("invalid route")
        return {**out,"tokens":body.get("usage",{}).get("total_tokens",0),**metadata(out["document"])}
    except Exception as e:return {"document":"unknown","metric":"abstain","error":type(e).__name__}
def expected_metric(q):
    r=route(q)
    if r:return r[0]
    low=q.lower()
    if "quick ratio" in low:return "quick_ratio"
    if "cash flow" in low and all(w in low for w in ("investing","financing")) and ("operating" in low or "operations" in low):return "cashflow_compare"
    return "rag"

def reformulate(q):
    synonyms={"net income":"net earnings profit attributable","gross margin":"gross profit cost of sales","operating margin":"operating income revenue expenses","tax rate":"effective income tax rate provision","liabilities":"balance sheet current liabilities debt deposits","cash flow":"net cash provided used activities","revenue":"net sales revenues","customer":"customers concentration commercial airline","dividend":"dividends distributions","production":"production rate deliveries aircraft"}
    terms=[v for k,v in synonyms.items() if k in q.lower()]
    return expand(q)+" "+" ".join(terms)

def citation_gate(answer,source_count):
    if not answer or "insufficient_evidence" in answer.lower() or "abstain" in answer.lower():return False
    ids=[int(x) for x in re.findall(r"\[(\d+)\]",answer)]
    return bool(ids) and all(1<=n<=source_count for n in ids)

def grounded_answer(q,sources,url):
    context="\n".join(f"[{i}] {s['doc']} page {s['page']+1}: {s['content'][:1000]}" for i,s in enumerate(sources[:4],1))
    payload={"model":"local","messages":[{"role":"system","content":"Answer only from source text. Cite [1] etc. If insufficient evidence output INSUFFICIENT_EVIDENCE. No calculations unless directly stated. Be concise."},{"role":"user","content":q+"\n"+context}],"temperature":0,"max_tokens":80}
    try:
        r=requests.post(url+"/chat/completions",json=payload,timeout=120);r.raise_for_status();body=r.json();answer=body["choices"][0]["message"]["content"]
        return answer,body.get("usage",{}).get("total_tokens",0)
    except Exception:return "INSUFFICIENT_EVIDENCE",0

class Engine:
    def __init__(self,pages,embed,score,cache,url,threshold=-3.0):
        self.pages=pages;self.by_doc={}
        for page in pages:self.by_doc.setdefault(page["doc"],[]).append(page)
        self.docs=sorted(self.by_doc);self.embed=embed;self.score=score;self.cache=cache;self.url=url; self.threshold=threshold
        self.indexes={};self.page_maps={(p["doc"],p["page"]):p for p in pages}
        self.hashes={d:hashlib.sha256("\n".join(p["text"] for p in self.by_doc[d]).encode()).hexdigest() for d in self.docs}
    def index(self,doc):
        if doc not in self.indexes:self.indexes[doc]=Index(enriched_chunks(self.by_doc[doc]),self.embed)
        return self.indexes[doc]
    def retrieve(self,q,doc,timing):
        idx=self.index(doc);start=time.perf_counter()
        ids=idx.rank(q,doc,"hybrid",40);timing["retrieval_ms"]+=(time.perf_counter()-start)*1000
        start=time.perf_counter()
        top=ids[:20]; scores=self.score(q,[idx.pages[i]["text"] for i in top])
        order=[i for _,i in sorted(zip(scores,top),key=lambda x:-x[0])]+ids[20:]
        timing["rerank_ms"]+=(time.perf_counter()-start)*1000
        seen=set(); unique=[]
        for i in order:
            p=idx.pages[i];key=(p["doc"],p["page"])
            if key not in seen:seen.add(key);unique.append(p)
        return unique[:10],max(scores) if scores else -100
    def query(self,q,doc_override=None):
        clock=time.perf_counter();timing={k:0.0 for k in ("routing_ms","index_ms","retrieval_ms","rerank_ms","extraction_ms","generation_ms")}
        result={"answer":"INSUFFICIENT_EVIDENCE","status":"abstain","retrieved":[],"attempts":0,"cache_hit":False}
        start=time.perf_counter();decision=route_model(q,self.docs,self.url);timing["routing_ms"]=(time.perf_counter()-start)*1000
        doc=doc_override or decision["document"];result["decision"]=decision;result["document"]=doc
        metric=expected_metric(q);result["expected_tool"]=metric
        if doc not in self.by_doc:return self.finish(result,timing,clock)
        start=time.perf_counter();self.index(doc);timing["index_ms"]=(time.perf_counter()-start)*1000
        # Cache deterministic results only; include question units, rule version, source hash and fiscal year.
        key=hashlib.sha256(json.dumps([self.hashes[doc],metric,metadata(doc)["fiscal_year"],q.lower(),"frozen-v2"]).encode()).hexdigest()
        for attempt,query in enumerate((q,reformulate(q)),1):
            sources,score=self.retrieve(query,doc,timing);result["attempts"]=attempt
            result["retrieved"]=[[p["doc"],p["page"]] for p in sources];result["top_rerank_score"]=score
            if attempt==1:result["first_retrieved"]=result["retrieved"]
            full=[self.page_maps[(p["doc"],p["page"])] for p in sources]
            start=time.perf_counter();out=None
            if metric!="rag" and decision.get("metric")==metric:
                out=self.cache.get(key)
                if out:result["cache_hit"]=True
                else:
                    out=financial_formula(q,full) if metric in ("quick_ratio","cashflow_compare") else extract(q,full,doc)
                    if out:self.cache.put(key,out)
                if out:
                    result.update({"status":"calculated","answer":out.get("answer",str(out.get("value"))),"extraction":out})
                    if "value" in out:result["quantity"]=quantity(out["value"],q,metric)
            timing["extraction_ms"]+=(time.perf_counter()-start)*1000
            if out:break
            if metric!="rag":continue
            # Low confidence triggers reformulation; after the one retry, fail closed.
            if score<self.threshold:continue
            start=time.perf_counter();answer,tokens=grounded_answer(q,sources,self.url);timing["generation_ms"]+=(time.perf_counter()-start)*1000
            result["generation_tokens"]=result.get("generation_tokens",0)+tokens
            if citation_gate(answer,min(4,len(sources))):
                result.update({"status":"cited_unverified","answer":answer});break
        return self.finish(result,timing,clock)
    def finish(self,result,timing,start):
        timing["total_ms"]=(time.perf_counter()-start)*1000;result["timing_ms"]={k:round(v,3) for k,v in timing.items()}
        LOG.info(json.dumps({"event":"query","document":result.get("document"),"status":result["status"],"attempts":result["attempts"],"timing_ms":result["timing_ms"],"cache_hit":result["cache_hit"]}))
        return result

