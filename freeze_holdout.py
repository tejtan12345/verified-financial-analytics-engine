"""Freeze a disjoint 50-question holdout without reading answer/evidence labels."""
import argparse,hashlib,json
from pathlib import Path
def main():
 p=argparse.ArgumentParser();p.add_argument("--questions",required=True);p.add_argument("--project",default=".");p.add_argument("--output",required=True);a=p.parse_args()
 root=Path(a.project)
 dev={r["id"] for name in ("results.json","numeric-v3.json") for r in json.loads((root/name).read_text(encoding="utf8"))["rows"]}
 prior_docs={r["doc"] for name in ("results.json","numeric-v3.json") for r in json.loads((root/name).read_text(encoding="utf8"))["rows"]}
 # All 50 metrics-generated prompts were inspected in earlier development; exclude entire category.
 # 3M examples were visible in official dataset preview; exclude the company.
 rows=[r for r in map(json.loads,Path(a.questions).read_text(encoding="utf8").splitlines()) if r["financebench_id"] not in dev and r["question_type"]!="metrics-generated" and r["doc_name"] not in prior_docs and r["company"]!="3M"]
 rows.sort(key=lambda r:hashlib.sha256(("financial-holdout-v1:"+r["financebench_id"]).encode()).hexdigest())
 if len(rows)<50:raise RuntimeError(f"Only {len(rows)} eligible")
 chosen=rows[:50]
 manifest={"seed":"financial-holdout-v1","selection":"hash lowest 50; excludes prior benchmark IDs/docs, all metrics-generated prompts, 3M preview examples","eligible":len(rows),"ids":[r["financebench_id"] for r in chosen],"doc_names":sorted({r["doc_name"] for r in chosen})}
 Path(a.output).write_text(json.dumps(manifest,indent=2),encoding="utf8")
 print("eligible",len(rows),"selected",len(chosen),"documents",len(manifest["doc_names"]))
if __name__=="__main__":main()
