"""Live tool planner smoke test on the retrieved AMD balance sheet, not a benchmark score."""
import argparse,json
from pathlib import Path
from financial_rag import ingest,Index
from retrieval_experiment import expand
from financial_agent import plan_and_execute,select_tool
def main():
    p=argparse.ArgumentParser();p.add_argument("--data",required=True);p.add_argument("--output",required=True);p.add_argument("--url",default="http://127.0.0.1:8092/v1");p.add_argument("--enum-route",action="store_true");a=p.parse_args()
    pages=ingest(a.data);idx=Index(pages);q="What is AMD's FY2022 quick ratio? Calculate using cash, short-term investments, accounts receivable and receivables from related parties divided by total current liabilities."
    ids=idx.rank(expand(q),"AMD_2022_10K","bm25",3);sources=[pages[i] for i in ids]
    result=select_tool(q,sources,a.url) if a.enum_route else plan_and_execute(q,sources,a.url)
    report={"scope":"live model-planned tool smoke test, not independent benchmark","question":q,"pages":[{"doc":p["doc"],"page":p["page"]+1} for p in sources],"result":result}
    Path(a.output).write_text(json.dumps(report,indent=2),encoding="utf8");print(json.dumps(report,indent=2))
if __name__=="__main__":main()

