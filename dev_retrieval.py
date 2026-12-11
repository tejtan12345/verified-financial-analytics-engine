"""Historical tuned numeric set: comparable known-document page BM25 baseline."""
import argparse,json
from pathlib import Path
from financial_rag import ingest,Index
def main():
 p=argparse.ArgumentParser();p.add_argument("--data",required=True);p.add_argument("--questions",required=True);p.add_argument("--dev",required=True);p.add_argument("--output",required=True);a=p.parse_args()
 ids={r["id"] for r in json.loads(Path(a.dev).read_text(encoding="utf8"))["rows"]}
 pages=ingest(a.data);idx=Index(pages);rows=[]
 for q in map(json.loads,Path(a.questions).read_text(encoding="utf8").splitlines()):
  if q["financebench_id"] not in ids:continue
  gold={(e.get("doc_name",e.get("evidence_doc_name",q["doc_name"])),e["evidence_page_num"]) for e in q["evidence"]}
  found={(pages[i]["doc"],pages[i]["page"]) for i in idx.rank(q["question"],q["doc_name"],"bm25",10)}
  rows.append({"id":q["financebench_id"],"hit_at_10":bool(found&gold)})
 result={"scope":"tuned 17 numeric questions; known-document page BM25 retrieval, not upgraded query pipeline","n":len(rows),"hit_at_10":sum(r["hit_at_10"] for r in rows)/len(rows),"rows":rows}
 Path(a.output).write_text(json.dumps(result,indent=2),encoding="utf8");print(result["hit_at_10"])
if __name__=="__main__":main()
