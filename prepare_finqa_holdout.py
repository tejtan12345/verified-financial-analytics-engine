"""Select official FinQA test questions that are also explicitly unseen by adapter training."""
import argparse,json,hashlib
from pathlib import Path
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument("--dataset",required=True);p.add_argument("--assignments",required=True);p.add_argument("--project",required=True);p.add_argument("--n",type=int,default=60);a=p.parse_args()
 root=Path(a.project);assign=json.loads(Path(a.assignments).read_text())["assignments"]
 data=json.loads(Path(a.dataset).read_text());eligible=[r["id"] for r in data if assign.get(r["id"])=="test"]
 ids=sorted(eligible,key=lambda x:hashlib.sha256(("finqa-v4-test-v1:"+x).encode()).hexdigest())[:a.n]
 manifest={"scope":"official FinQA public test intersected with adapter author's company-held-out test assignment; fixed SHA256 sample without gold labels","eligible":len(eligible),"ids":ids,"dataset_sha256":digest(a.dataset),"author_manifest_sha256":digest(a.assignments)}
 (root/"finqa-holdout-manifest.json").write_text(json.dumps(manifest,indent=2))
 (root/"finqa-ablation-manifest.json").write_text(json.dumps({**manifest,"ids":ids[:20],"scope":"first 20 pre-registered holdout IDs; matched base-model ablation"},indent=2))
 files=["finqa_adapter.py","finqa_adapter_eval.py","finqa_eval.py","verified_analytics.py","adapter-prompt.json","financial_rag.py","rerank_experiment.py","finqa-holdout-manifest.json","finqa-ablation-manifest.json"]
 (root/"finqa-lock.json").write_text(json.dumps({f:digest(root/f) for f in files},indent=2))
 print("eligible",len(eligible),"sample",len(ids),"ablation",len(ids[:20]))
if __name__=="__main__":main()
