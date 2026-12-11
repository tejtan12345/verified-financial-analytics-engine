import argparse,json,time,math,re
from pathlib import Path
from statement_store import ingest_pdfs,metric
from verified_analytics import FactStore
from numeric_metrics import route
def main():
 p=argparse.ArgumentParser();p.add_argument("--data",required=True);p.add_argument("--questions",required=True);p.add_argument("--dev",required=True);p.add_argument("--db",required=True);p.add_argument("--output",required=True);a=p.parse_args()
 s=FactStore(a.db);t=time.perf_counter();ing=ingest_pdfs(a.data,s);ing["ingest_seconds"]=time.perf_counter()-t
 ids={r["id"] for r in json.loads(Path(a.dev).read_text())["rows"]};rows=[]
 for q in map(json.loads,Path(a.questions).read_text(encoding="utf8").splitlines()):
    if q["financebench_id"] not in ids:continue
    name=route(q["question"])[0];doc=q["doc_name"];year=int(re.search(r"_(\d{4})_",doc)[1])
    try:
        r=metric(s,doc,year,name);v=r["value"]
        if "usd millions" in q["question"].lower():v/=1e6
        if "usd billions" in q["question"].lower():v/=1e9
        g=float(re.search(r"[-+]?\d[\d,]*(?:\.\d+)?",q["answer"])[0].replace(",",""))
        correct=math.isclose(v,g,rel_tol=.005,abs_tol=.015);out={"result":r,"value":v,"correct":correct}
    except Exception as ex:out={"reason":str(ex),"correct":False}
    rows.append({"id":q["financebench_id"],"question":q["question"],"gold":q["answer"],**out})
 result={"scope":"historical tuned 17-case scan using new SQL-backed generic statement parser; not independent test","ingestion":ing,"n":len(rows),"correct":sum(r["correct"] for r in rows),"answered":sum("value" in r for r in rows),"rows":rows}
 Path(a.output).write_text(json.dumps(result,indent=2),encoding="utf8");print({k:v for k,v in result.items() if k not in ("rows","ingestion")})
if __name__=="__main__":main()
