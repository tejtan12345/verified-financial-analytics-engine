import argparse,json
from pathlib import Path
from financial_rag import ingest,Index
from retrieval_experiment import expand
from structured import financial_formula
def main():
    p=argparse.ArgumentParser();p.add_argument("--data",required=True);p.add_argument("--output",required=True);args=p.parse_args()
    root=Path(args.data); pages=ingest(root);index=Index(pages);docs={p["doc"] for p in pages};rows=[]
    for q in map(json.loads,(root/"questions.jsonl").read_text(encoding="utf8").splitlines()):
        if q["doc_name"] not in docs:continue
        candidates=[pages[i] for i in index.rank(expand(q["question"]),q["doc_name"],"bm25",10)]
        result=financial_formula(q["question"],candidates)
        if result:rows.append({"id":q["financebench_id"],"question":q["question"],"gold_answer":q["answer"],"result":result})
    report={"scope":"deterministic arithmetic route; no LLM; unsupported questions are excluded from result rows","total_questions":21,"answered":len(rows),"rows":rows}
    Path(args.output).write_text(json.dumps(report,indent=2),encoding="utf8")
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
