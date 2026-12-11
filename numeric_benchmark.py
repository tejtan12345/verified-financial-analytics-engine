"""Evaluate all metrics-generated questions matched by a documented, fixed route."""
import argparse,json,math,re
from pathlib import Path
import requests
from download_data import BASE
from financial_rag import ingest
from numeric_metrics import route,extract
def main():
    p=argparse.ArgumentParser();p.add_argument("--questions",required=True);p.add_argument("--data",required=True);p.add_argument("--output",required=True);a=p.parse_args()
    qs=[q for q in map(json.loads,Path(a.questions).read_text(encoding="utf8").splitlines()) if q["question_type"]=="metrics-generated" and route(q["question"])]
    root=Path(a.data);root.mkdir(parents=True,exist_ok=True)
    for doc in sorted({q["doc_name"] for q in qs}):
        file=root/f"{doc}.pdf"
        if not file.exists():
            r=requests.get(f"{BASE}/pdfs/{doc}.pdf",timeout=120);r.raise_for_status();file.write_bytes(r.content)
        print("downloaded",doc,flush=True)
    pages=ingest(root);rows=[]
    for q in qs:
        result=extract(q["question"],[p for p in pages if p["doc"]==q["doc_name"]],q["doc_name"])
        gold=float(re.search(r"[-+]?\d[\d,]*(?:\.\d+)?",q["answer"])[0].replace(",",""))
        correct=bool(result and math.isclose(result["value"],gold,rel_tol=.005,abs_tol=.015))
        rows.append({"id":q["financebench_id"],"doc":q["doc_name"],"question":q["question"],"gold_answer":q["answer"],"prediction":result,"correct":correct})
    report={"scope":"Exploratory deterministic numeric metric extraction; question-type regex selected all matching direct questions, no gold evidence used for extraction; no LLM calls","questions":len(rows),"documents":len({q["doc_name"] for q in qs}),"pages":len(pages),"answered":sum(r["prediction"] is not None for r in rows),"correct":sum(r["correct"] for r in rows),"rows":rows}
    Path(a.output).write_text(json.dumps(report,indent=2),encoding="utf8");print(json.dumps({k:v for k,v in report.items() if k!="rows"},indent=2))
if __name__=="__main__":main()
