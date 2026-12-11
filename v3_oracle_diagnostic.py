"""Post-run diagnostic: supply gold page location, never gold answer, to isolate generation failure."""
import argparse,hashlib,json
from pathlib import Path
import pymupdf
from platform_v3 import answer
def main():
 p=argparse.ArgumentParser();p.add_argument("--data",required=True);p.add_argument("--output",required=True);p.add_argument("--url",default="http://127.0.0.1:8093/v1");a=p.parse_args()
 root=Path(__file__).resolve().parent
 rows=json.loads((root/"v3-results.json").read_text())["rows"];grades={r["id"]:r["grade"] for r in json.loads((root/"v3-semantic-audit.json").read_text())["rows"]}
 failed=[r for r in rows if r["group"]=="fresh" and grades[r["id"]]!="correct"]
 failed.sort(key=lambda r:hashlib.sha256(("oracle-diagnostic:"+r["id"]).encode()).hexdigest())
 results=[]
 for r in failed[:5]:
  pages=[]
  for doc,page in r["gold_pages"]:
   file=Path(a.data)/(doc+".pdf")
   if not file.exists():continue
   with pymupdf.open(file) as pdf:pages.append({"doc":doc,"page":page,"text":pdf[page].get_text(sort=True)})
  out=answer(r["question"],pages,a.url)
  results.append({"id":r["id"],"question":r["question"],"gold_answer":r["gold_answer"],"oracle_answer":out})
  Path(a.output).write_text(json.dumps({"scope":"oracle gold-page diagnostic; not genuine QA benchmark, 5 previously failed fresh cases","rows":results},indent=2),encoding="utf8")
  print(len(results),r["id"],out["status"],flush=True)
if __name__=="__main__":main()
