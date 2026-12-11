import argparse,json,hashlib,statistics,math
from pathlib import Path
from finqa_adapter import generate
from verified_analytics import FactStore
from rerank_experiment import reranker
from finqa_eval import score
def main():
 p=argparse.ArgumentParser();p.add_argument("--dataset",required=True);p.add_argument("--assignments",required=True);p.add_argument("--output",required=True);p.add_argument("--database",required=True);p.add_argument("--reranker");p.add_argument("--n",type=int,default=12);p.add_argument("--seed",default="finqa-adapter-dev");p.add_argument("--split",choices=["fit","dev","test"],default="dev");p.add_argument("--manifest");p.add_argument("--lock");p.add_argument("--url",default="http://127.0.0.1:8094/v1");a=p.parse_args()
 if a.lock:
    root=Path(__file__).resolve().parent
    lock=json.loads(Path(a.lock).read_text())
    assert all(hashlib.sha256((root/k).read_bytes()).hexdigest()==v for k,v in lock.items()),"Frozen source changed"
 data=json.loads(Path(a.dataset).read_text(encoding="utf8"));by_id={x["id"]:x for x in data};assign=json.loads(Path(a.assignments).read_text())["assignments"]
 eligible=[x for x in by_id if assign.get(x)==a.split]
 if a.manifest:ids=json.loads(Path(a.manifest).read_text())["ids"]
 else:ids=sorted(eligible,key=lambda x:hashlib.sha256((a.seed+":"+x).encode()).hexdigest())[:a.n]
 assert len(ids)==len(set(ids)) and set(ids)<=set(eligible),"split overlap"
 store=FactStore(a.database);ranker=reranker(a.reranker) if a.reranker else None
 preds=[]
 for i,id in enumerate(ids,1):
    row=by_id[id];item={k:row[k] for k in ("id","table","pre_text","post_text")};item["question"]=row["qa"]["question"]
    out=generate(item,a.url,ranker,store);preds.append({"id":id,"question":item["question"],"result":out})
    Path(a.output+".predictions").write_text(json.dumps({"completed":i,"rows":preds},indent=2),encoding="utf8")
    print(i,out["status"],out.get("value"),out.get("program"),out.get("reason",""),flush=True)
 rows=[]
 for r in preds:
    q=by_id[r["id"]]["qa"];strict,norm=score(r["result"].get("value"),q["exe_ans"],r["question"])
    raw=by_id[r["id"]]
    selected=r["result"]["selected_text"]
    support=set(f"table_{i}" for i in range(len(raw["table"])))
    for ref in selected:
        prefix,num=ref.rsplit("_",1)
        pos=int(num)+(len(raw["pre_text"]) if prefix=="post" else 0)
        support.add(f"text_{pos}")
    gold_sources=set(q["gold_inds"]);recall=len(support&gold_sources)/len(gold_sources) if gold_sources else 1
    rows.append({**r,"gold_answer":q["exe_ans"],"gold_program":q["program"],"strict":strict,"normalized_numeric":norm,"source_recall":recall,"all_gold_sources":recall==1})
 report={"scope":"FinQA supplied full table plus retrieved text, no gold evidence; intersect official split with adapter author's specified company split; sample, not full leaderboard","adapter_split":a.split,"eligible":len(eligible),"n":len(rows),"strict_execution_correct":sum(r["strict"] for r in rows),"normalized_numeric_correct":sum(r["strict"] or r["normalized_numeric"] for r in rows),"answered":sum(r["result"]["status"]=="calculated" for r in rows),"facts":store.count(),"mean_gold_source_recall":sum(r["source_recall"] for r in rows)/len(rows),"all_gold_sources_retrieved":sum(r["all_gold_sources"] for r in rows),"median_seconds":statistics.median(r["result"]["seconds"] for r in rows),"model_tokens":sum(r["result"].get("tokens",0) for r in rows),"rows":rows}
 Path(a.output).write_text(json.dumps(report,indent=2),encoding="utf8");print(json.dumps({k:v for k,v in report.items() if k!="rows"},indent=2))
if __name__=="__main__":main()

