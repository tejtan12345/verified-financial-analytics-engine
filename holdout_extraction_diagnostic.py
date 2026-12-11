"""Post-run diagnostic; frozen extractor receives the correct document, not gold evidence."""
import argparse,json,math
from pathlib import Path
import pymupdf
from platform_v2 import expected_metric
from numeric_metrics import extract
from structured import financial_formula
from financial_rag import normalized,numeric_values
def main():
 p=argparse.ArgumentParser();p.add_argument("--result",required=True);p.add_argument("--data",required=True);p.add_argument("--output",required=True);a=p.parse_args()
 rows=[]
 for row in json.loads(Path(a.result).read_text(encoding="utf8"))["rows"]:
  m=row["expected_tool"]
  if m=="rag":continue
  doc=row["doc"];pages=[]
  with pymupdf.open(Path(a.data)/(doc+".pdf")) as pdf:
   for page in pdf:
    text=page.get_text(sort=True).strip()
    if text:pages.append({"doc":doc,"page":page.number,"text":text})
  q=row["question"];r=financial_formula(q,pages) if m in ("quick_ratio","cashflow_compare") else extract(q,pages,doc)
  rows.append({"id":row["id"],"expected_tool":m,"question":q,"gold_answer":row["gold_answer"],"extraction":r})
 report={"scope":"post-run frozen parser diagnostic with oracle document and full-page scan, no gold evidence supplied to extractor; not the primary holdout pipeline","rows":rows}
 Path(a.output).write_text(json.dumps(report,indent=2),encoding="utf8");print(json.dumps(report,indent=2))
if __name__=="__main__":main()
