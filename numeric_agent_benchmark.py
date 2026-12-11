"""Live LLM selects bounded numeric tools; previously executed extraction results are replayed."""
import argparse,json,time,statistics
from pathlib import Path
import requests
from numeric_metrics import RULES,route
from numeric_router import choose
def main():
    p=argparse.ArgumentParser();p.add_argument("--numeric",required=True);p.add_argument("--output",required=True);p.add_argument("--url",default="http://127.0.0.1:8092/v1");a=p.parse_args()
    source=json.loads(Path(a.numeric).read_text(encoding="utf8"))
    rows=[]
    for row in source["rows"]:
        expected=route(row["question"])[0]
        decision=choose(row["question"],a.url)
        match=decision["metric"]==expected
        result=row["prediction"] if match else None
        rows.append({"id":row["id"],"question":row["question"],"gold_answer":row["gold_answer"],"expected_tool":expected,"decision":decision,"routing_correct":match,"prediction":result,"correct":bool(match and row["correct"])})
        report={"scope":"Live Qwen2.5-3B tool routing with offline replay of deterministic PDF extraction; 17 selected metrics-generated questions, exploratory","completed":len(rows),"route_correct":sum(x["routing_correct"] for x in rows),"correct":sum(x["correct"] for x in rows),"answered":sum(x["prediction"] is not None for x in rows),"median_routing_seconds":statistics.median(x["decision"]["seconds"] for x in rows),"tokens":sum(x["decision"].get("tokens",0) for x in rows),"rows":rows}
        Path(a.output).write_text(json.dumps(report,indent=2),encoding="utf8")
        print(len(rows),expected,decision["metric"],rows[-1]["correct"],flush=True)
if __name__=="__main__":main()

