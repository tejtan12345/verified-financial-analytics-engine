import argparse,json,hashlib,statistics,math
from pathlib import Path
from verified_analytics import run_item,FactStore
def score(value,gold,question):
    if isinstance(gold,str):
        try:gold=float(gold)
        except ValueError:return str(value).lower()==gold.lower(),False
    try:
        v=float(value);g=float(gold)
    except (ValueError,TypeError):return False,False
    strict=round(v,5)==round(g,5)
    # Secondary tolerant numeric metric; no unit adjustment unless the question explicitly mentions percent.
    norm=math.isclose(v,g,rel_tol=0.005,abs_tol=0.00005)
    if any(w in question.lower() for w in ("percent","%")):
        norm=norm or math.isclose(v*100,g,rel_tol=.005,abs_tol=.00005) or math.isclose(v/100,g,rel_tol=.005,abs_tol=.00005)
    return strict,norm
def main():
 p=argparse.ArgumentParser();p.add_argument("--dataset",required=True);p.add_argument("--output",required=True);p.add_argument("--database",required=True);p.add_argument("--n",type=int,default=12);p.add_argument("--seed",default="finqa-v4-dev");p.add_argument("--url",default="http://127.0.0.1:8094/v1");p.add_argument("--manifest");a=p.parse_args()
 data=json.loads(Path(a.dataset).read_text(encoding="utf8"));by_id={x["id"]:x for x in data}
 ids=json.loads(Path(a.manifest).read_text())["ids"] if a.manifest else sorted(by_id,key=lambda x:hashlib.sha256((a.seed+":"+x).encode()).hexdigest())[:a.n]
 store=FactStore(a.database);pred=[]
 for i,id in enumerate(ids,1):
    row=by_id[id]
    # Strip all annotation fields before any model/retrieval/engine call.
    item={k:row[k] for k in ("id","table","pre_text","post_text")};item["question"]=row["qa"]["question"]
    result=run_item(item,a.url,store);pred.append({"id":id,"question":item["question"],"result":result})
    Path(a.output+".predictions").write_text(json.dumps({"completed":i,"rows":pred},indent=2),encoding="utf8")
    print(i,result["status"],result.get("value"),result["model"].get("expression"),flush=True)
 rows=[]
 for r in pred:
    truth=by_id[r["id"]]["qa"];value=r["result"].get("value");strict,norm=score(value,truth["exe_ans"],r["question"])
    rows.append({**r,"gold_answer":truth["exe_ans"],"gold_program":truth["program"],"strict":strict,"normalized_numeric":norm})
 report={"scope":"FinQA supplied document excerpt/table; model program planning and deterministic evaluation; sample, not official leaderboard","n":len(rows),"strict_execution_correct":sum(r["strict"] for r in rows),"normalized_numeric_correct":sum(r["normalized_numeric"] or r["strict"] for r in rows),"answered":sum(r["result"]["status"]=="calculated" for r in rows),"facts":store.count(),"median_seconds":statistics.median(r["result"]["total_seconds"] for r in rows),"tokens":sum(r["result"]["model"].get("tokens",0) for r in rows),"rows":rows}
 Path(a.output).write_text(json.dumps(report,indent=2),encoding="utf8"); print(json.dumps({k:v for k,v in report.items() if k!="rows"},indent=2))
if __name__=="__main__":main()
