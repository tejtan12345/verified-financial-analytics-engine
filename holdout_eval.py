"""Run pre-registered holdout; predictions recorded before gold scoring."""
import argparse,hashlib,json,time,statistics,math,logging,re
from pathlib import Path
import numpy as np
from platform_v2 import Engine,Cache,expected_metric,metadata
from financial_rag import ingest,embeddings,Index,normalized,numeric_values
from rerank_experiment import reranker
FILES=("platform_v2.py","numeric_metrics.py","structured.py","financial_rag.py","retrieval_experiment.py","rerank_experiment.py","tools.py","holdout_eval.py","holdout-manifest.json")
def hashes(root):
 return {f:hashlib.sha256((root/f).read_bytes()).hexdigest() for f in FILES}
def summary(rows):
 n=len(rows)
 if not n:return {}
 s={"n":n,"metadata_accuracy":sum(r["metadata_correct"] for r in rows)/n,"tool_routing_accuracy":sum(r["tool_correct"] for r in rows)/n,"hit_at_10":sum(r["hit_at_10"] for r in rows)/n,"first_hit_at_10":sum(r["first_hit_at_10"] for r in rows)/n,"known_doc_bm25_hit_at_10":sum(r["baseline_hit"] for r in rows)/n,"strict_qa_accuracy":sum(r["correct"] for r in rows)/n,"abstention_rate":sum(r["abstain"] for r in rows)/n,"strict_false_answer_rate_all":sum(not r["abstain"] and not r["correct"] for r in rows)/n,"retry_rate":sum(r["result"]["attempts"]>1 for r in rows)/n}
 calc=[r for r in rows if r["expected_tool"]!="rag"]
 s["deterministic_eligible"]=len(calc);s["deterministic_extraction_accuracy"]=sum(r["correct"] and r["result"]["status"]=="calculated" for r in calc)/len(calc) if calc else None
 s["latency_ms"]={k:{f"p{p}":float(np.percentile([r["result"]["timing_ms"][k] for r in rows],p)) for p in (50,95,99)} for k in rows[0]["result"]["timing_ms"]}
 return s
def evaluate(pred,truth,pages):
 lookup={q["financebench_id"]:q for q in truth}
 page_index=Index(pages)
 rows=[]
 for p in pred:
  q=lookup[p["id"]];r=p["result"];gold={(e.get("doc_name",e.get("evidence_doc_name",q["doc_name"])),e["evidence_page_num"]) for e in q["evidence"]}
  baseline=[pages[i] for i in page_index.rank(q["question"],q["doc_name"],"bm25",10)]
  abstain=r["status"]=="abstain";correct=False
  if not abstain:
   if "quantity" in r:
    vals=numeric_values(q["answer"])
    if len(vals)==1:correct=math.isclose(r["quantity"]["value"],vals[0],rel_tol=.005,abs_tol=.015)
   if not correct:correct=normalized(r["answer"])==normalized(q["answer"])
  rows.append({**p,"doc":q["doc_name"],"gold_answer":q["answer"],"gold_pages":sorted(gold),"metadata_correct":r.get("document")==q["doc_name"],"tool_correct":r["decision"].get("metric")==expected_metric(q["question"]),"expected_tool":expected_metric(q["question"]),"hit_at_10":bool(set(map(tuple,r["retrieved"]))&gold),"first_hit_at_10":bool(set(map(tuple,r.get("first_retrieved",[])))&gold),"baseline_hit":bool({(x["doc"],x["page"]) for x in baseline}&gold),"correct":correct,"abstain":abstain})
 return rows
def main():
 p=argparse.ArgumentParser();p.add_argument("--questions",required=True);p.add_argument("--data",required=True);p.add_argument("--embeddings",required=True);p.add_argument("--reranker",required=True);p.add_argument("--manifest",required=True);p.add_argument("--lock",required=True);p.add_argument("--output",required=True);p.add_argument("--cache",required=True);p.add_argument("--url",default="http://127.0.0.1:8092/v1");p.add_argument("--freeze",action="store_true");a=p.parse_args()
 root=Path(__file__).resolve().parent
 if a.freeze:
  Path(a.lock).write_text(json.dumps(hashes(root),indent=2),encoding="utf8");return
 assert hashes(root)==json.loads(Path(a.lock).read_text(encoding="utf8")),"Frozen code changed"
 manifest=json.loads(Path(a.manifest).read_text(encoding="utf8"));ids=manifest["ids"]
 raw=[q for q in map(json.loads,Path(a.questions).read_text(encoding="utf8").splitlines()) if q["financebench_id"] in ids]
 questions={q["financebench_id"]:q["question"] for q in raw}
 start=time.perf_counter();pages=ingest(a.data);ingest_seconds=time.perf_counter()-start
 page_count=len(pages);engine=Engine(pages,embeddings(a.embeddings),reranker(a.reranker),Cache(a.cache),a.url)
 predictions=[]
 for i,id in enumerate(ids,1):
  q=questions[id];result=engine.query(q);predictions.append({"id":id,"question":q,"result":result})
  Path(a.output+".predictions").write_text(json.dumps({"completed":i,"predictions":predictions},indent=2),encoding="utf8")
  print(f"{i}/{len(ids)} {result.get('document')} {result['status']} {result['timing_ms']['total_ms']:.0f}ms",flush=True)
 # Gold answers and evidence accessed only after all predictions are written.
 rows=evaluate(predictions,raw,pages)
 report={"scope":"50-question frozen disjoint FinanceBench holdout; document selection from user query; strict QA scoring is conservative, not semantic correctness","pages":page_count,"documents":len(engine.docs),"chunks_indexed":sum(len(idx.pages) for idx in engine.indexes.values()),"ingest_seconds":ingest_seconds,"summary":summary(rows),"rows":rows}
 Path(a.output).write_text(json.dumps(report,indent=2),encoding="utf8");print(json.dumps(report["summary"],indent=2),flush=True)
if __name__=="__main__":main()
