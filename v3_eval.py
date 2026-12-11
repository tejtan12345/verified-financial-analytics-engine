"""Run V3 regression and fresh question-disjoint evaluation. Gold labels used after predictions."""
import argparse,json,hashlib,time,statistics,math
from pathlib import Path
import pymupdf
from financial_rag import embeddings,normalized,numeric_values
from rerank_experiment import reranker
from platform_v3 import Pipeline
from calculations_v3 import select_tool
FROZEN=("platform_v3.py","calculations_v3.py","v3_eval.py","v3-manifest.json","numeric_metrics.py","structured.py","financial_rag.py","platform_v2.py","retrieval_experiment.py","rerank_experiment.py","tools.py")
def hashes(root):return {f:hashlib.sha256((root/f).read_bytes()).hexdigest() for f in FROZEN}
def ingest_docs(root,docs):
    result=[]
    for doc in sorted(docs):
        with pymupdf.open(root/(doc+".pdf")) as pdf:
            for page in pdf:
                text=page.get_text(sort=True).strip()
                if text:result.append({"doc":doc,"page":page.number,"text":text})
    return result
def main():
    p=argparse.ArgumentParser();p.add_argument("--data",required=True);p.add_argument("--questions",required=True);p.add_argument("--embeddings",required=True);p.add_argument("--reranker",required=True);p.add_argument("--output",required=True);p.add_argument("--lock",required=True);p.add_argument("--url",default="http://127.0.0.1:8093/v1");p.add_argument("--freeze",action="store_true");a=p.parse_args()
    root=Path(__file__).resolve().parent
    if a.freeze:Path(a.lock).write_text(json.dumps(hashes(root),indent=2));return
    assert hashes(root)==json.loads(Path(a.lock).read_text()),"changed frozen configuration"
    fresh=json.loads((root/"v3-manifest.json").read_text())
    raw={r["financebench_id"]:r for r in map(json.loads,Path(a.questions).read_text(encoding="utf8").splitlines())}
    old=json.loads((root/"holdout-results.json").read_text())["rows"]
    # Regression set: all three failed supported tools and 9 deterministic-hash narrative cases.
    numeric=[r for r in old if r["expected_tool"]!="rag"]
    narrative=sorted((r for r in old if r["expected_tool"]=="rag"),key=lambda r:hashlib.sha256(("v3-regression:"+r["id"]).encode()).hexdigest())[:9]
    regression=numeric+narrative
    docs={p.stem for p in Path(a.data).glob("*.pdf")}
    # Ingest only documents needed for the known-doc regression and fresh metadata corpus.
    # Fresh routing sees the real available document IDs, not the reference doc.
    pages=ingest_docs(Path(a.data),docs);engine=Pipeline(pages,embeddings(a.embeddings),reranker(a.reranker),a.url)
    predictions=[]
    for group,row in [("regression",r) for r in regression]+[("fresh",{"id":id,"question":raw[id]["question"]}) for id in fresh["ids"]]:
        q=row["question"]
        if group=="regression":
            # Replay exact V2 predicted document and pages; arithmetic tools may scan that filing.
            selected=row["result"].get("document");replay=row["result"].get("retrieved",[])
            result=engine.query(q,selected,replay)
        else:result=engine.query(q)
        predictions.append({"id":row["id"],"question":q,"group":group,"result":result})
        Path(a.output+".predictions").write_text(json.dumps({"completed":len(predictions),"rows":predictions},indent=2),encoding="utf8")
        print(len(predictions),group,result.get("document"),result["status"],round(result["seconds"],2),flush=True)
    results=[]
    for row in predictions:
        truth=raw[row["id"]];r=row["result"];gold={(e.get("doc_name",e.get("evidence_doc_name",truth["doc_name"])),e["evidence_page_num"]) for e in truth["evidence"]}
        hits=bool(set(map(tuple,r["retrieved"]))&gold)
        results.append({**row,"gold_answer":truth["answer"],"gold_doc":truth["doc_name"],"gold_pages":sorted(gold),"metadata_correct":r["document"]==truth["doc_name"],"hit_at_10":hits,"strict_exact":normalized(r["answer"])==normalized(truth["answer"]),"abstain":r["status"]=="abstain"})
    groups={}
    for group in ("regression","fresh"):
        rows=[r for r in results if r["group"]==group]
        groups[group]={"n":len(rows),"metadata_correct":sum(r["metadata_correct"] for r in rows),"retrieval_hits":sum(r["hit_at_10"] for r in rows),"strict_exact":sum(r["strict_exact"] for r in rows),"abstentions":sum(r["abstain"] for r in rows),"median_seconds":statistics.median(r["result"]["seconds"] for r in rows),"tokens":sum(r["result"]["tokens"] for r in rows)}
    report={"scope":"V3 regression replay (tuned/previously observed) and fresh 23 question-disjoint FinanceBench questions; independent semantic adjudication not included","pages":len(pages),"documents":len(docs),"summary":groups,"rows":results}
    Path(a.output).write_text(json.dumps(report,indent=2),encoding="utf8");print(json.dumps(groups,indent=2))
if __name__=="__main__":main()
