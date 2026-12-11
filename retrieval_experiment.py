"""Finance-aware retrieval experiment. Uses general accounting vocabulary, not gold labels."""
import argparse,json,re,time
from pathlib import Path
from financial_rag import Index,ingest
def expand(q):
    low=q.lower(); additions=[]
    rules=[
        ("quick ratio|liquidity profile|current ratio","consolidated balance sheets current assets current liabilities cash equivalents short term investments receivables inventories"),
        ("cash flow|cashflow|cash flows","consolidated statements cash flows operating investing financing activities net cash provided used"),
        ("revenue change|operating margin change|operating income change","management discussion analysis results operations net revenue operating income increased decreased primarily due"),
        ("products and services|major products","business products services segments products portfolio"),
        ("customer concentration|concentration of customers","customer concentration significant customer accounted percent net revenue"),
        ("reporting segment|segment sales|segment revenue","segment information reporting segments revenue net sales operating segment"),
        ("capital expenditure|capex","consolidated statements cash flows capital expenditures purchases property plant equipment"),
        ("gross margin|gross profit","consolidated statements income gross profit net revenue cost sales"),
        ("debt|leverage|solvency","consolidated balance sheets long term debt total liabilities equity"),
        ("net income|earnings per share","consolidated statements income net income earnings per share"),
        ("research and development|r&d","research development expense operating expenses"),
        ("balance sheet|total assets|working capital","consolidated balance sheets total assets current assets liabilities")]
    for pattern,words in rules:
        if re.search(pattern,low): additions.append(words)
    return q+" "+" ".join(additions)
def main():
    parser=argparse.ArgumentParser();parser.add_argument("--data",required=True);parser.add_argument("--output",required=True);args=parser.parse_args()
    root=Path(args.data); pages=ingest(root); index=Index(pages)
    docs={p["doc"] for p in pages}
    rows=[]
    for q in map(json.loads,(root/"questions.jsonl").read_text(encoding="utf8").splitlines()):
        if q["doc_name"] not in docs: continue
        gold={(e.get("doc_name",e.get("evidence_doc_name",q["doc_name"])),e["evidence_page_num"]) for e in q["evidence"]}
        row={"id":q["financebench_id"],"doc":q["doc_name"],"modes":{}}
        for mode,query in [("baseline",q["question"]),("expanded",expand(q["question"]))]:
            start=time.perf_counter(); ids=index.rank(query,q["doc_name"],"bm25",10)
            found=[(pages[i]["doc"],pages[i]["page"]) for i in ids]
            ranks=[j for j,k in enumerate(found,1) if k in gold]
            row["modes"][mode]={"hit_at_3":bool(ranks and ranks[0]<=3),"hit_at_10":bool(ranks),"mrr":1/ranks[0] if ranks else 0,"recall_at_10":len(set(found)&gold)/len(gold),"seconds":time.perf_counter()-start}
        rows.append(row)
    groups={"all":rows,"development_AMD":[r for r in rows if r["doc"]=="AMD_2022_10K"],"other_companies":[r for r in rows if r["doc"]!="AMD_2022_10K"]}
    summary={group:{mode:{key:sum(r["modes"][mode][key] for r in items)/len(items) for key in ("hit_at_3","hit_at_10","recall_at_10","mrr","seconds")} for mode in ("baseline","expanded")} for group,items in groups.items()}
    report={"scope":"Exploratory query expansion informed by AMD examples; other companies not used to design rules, not independent benchmark validation","summary":summary,"rows":rows}
    Path(args.output).write_text(json.dumps(report,indent=2),encoding="utf8")
    print(json.dumps(summary,indent=2))
if __name__=="__main__": main()
