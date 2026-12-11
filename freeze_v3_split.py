"""V3 split: remaining eligible FinanceBench records, disjoint from prior 50 and dev set."""
import argparse,json,hashlib
from pathlib import Path
def main():
 p=argparse.ArgumentParser();p.add_argument("--questions",required=True);p.add_argument("--project",default=".");p.add_argument("--output",required=True);a=p.parse_args()
 root=Path(a.project)
 prior=json.loads((root/"holdout-manifest.json").read_text(encoding="utf8"))
 excluded=set(prior["ids"])
 prior_docs={r["doc"] for name in ("results.json","numeric-v3.json") for r in json.loads((root/name).read_text(encoding="utf8"))["rows"]}
 eligible=[r for r in map(json.loads,Path(a.questions).read_text(encoding="utf8").splitlines()) if r["financebench_id"] not in excluded and r["question_type"]!="metrics-generated" and r["doc_name"] not in prior_docs and r["company"]!="3M"]
 eligible.sort(key=lambda r:hashlib.sha256(("financial-v3:"+r["financebench_id"]).encode()).hexdigest())
 manifest={"scope":"remaining eligible records; question-disjoint from V2 and original development; some filing PDFs overlap V2 corpus, not document-disjoint","ids":[r["financebench_id"] for r in eligible],"doc_names":sorted({r["doc_name"] for r in eligible})}
 Path(a.output).write_text(json.dumps(manifest,indent=2),encoding="utf8")
 print(len(eligible),len(manifest["doc_names"]))
if __name__=="__main__":main()
