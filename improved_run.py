"""Second-stage empirical run: stronger local instruction model and multi-retriever evidence."""
import argparse,json,time,re,statistics
from pathlib import Path
from collections import Counter
from financial_rag import ingest,Index,tokenize,evaluate_answer
from retrieval_experiment import expand
import requests

def excerpts(text,q,max_chars=2400):
    # Select query-relevant contiguous text passage; preserve financial row structure.
    words=set(tokenize(expand(q)))-{"the","what","how","for","in","of","and","as","to","a","is","did","does","that","by","it","was"}
    if len(text)<=max_chars: return text
    lines=text.splitlines(keepends=True); windows=[]; cursor=0
    for i,line in enumerate(lines):
        if i%4==0:
            snippet=text[cursor:cursor+max_chars]
            windows.append((sum(1 for w in words if w in set(tokenize(snippet))),-cursor,snippet))
        cursor+=len(line)
    return max(windows,key=lambda w:w[:2])[2]

def run(args):
    root=Path(args.data); pages=ingest(root); idx=Index(pages)
    base=json.loads(Path(args.baseline).read_text(encoding="utf8"))["rows"]
    rerank={r["id"]:r for r in json.loads(Path(args.rerank).read_text(encoding="utf8"))["rows"]}
    lookup={(p["doc"],p["page"]):p for p in pages}
    rows=[]
    for q in base:
        question=q["question"]; doc=q["doc"]
        # This is an exploratory routing policy selected after observing first-run retrieval.
        expanded=idx.rank(expand(question),doc,"bm25",5)
        ranked=[tuple(x) for x in q["retrieval"]["dense"]["pages"][:2]]
        rr=[tuple(x) for x in rerank[q["id"]]["modes"]["rerank"]["pages"][:2]]
        exp=[(pages[i]["doc"],pages[i]["page"]) for i in expanded[:2]]
        # One candidate from each retrieval path, then fill unique pages to four.
        keys=list(dict.fromkeys([ranked[0],rr[0],exp[0]]+ranked+rr+exp))[:4]
        context="\n\n".join(f"SOURCE [{i}] PDF page {key[1]+1}:\n{excerpts(lookup[key]['text'],question)}" for i,key in enumerate(keys,1))
        prompt=f"Use only the supplied annual filing excerpts. Answer the exact question, do not invent financial numbers, and cite [1] etc. If the excerpts cannot support an answer, output ABSTAIN. Be concise.\nQuestion: {question}\n{context}"
        payload={"model":"local","messages":[{"role":"system","content":"You are a financial analyst who grounds answers in citations and computes arithmetic carefully."},{"role":"user","content":prompt}],"temperature":0,"max_tokens":120}
        start=time.perf_counter()
        try:
            r=requests.post(args.url+"/chat/completions",json=payload,timeout=150);r.raise_for_status();body=r.json();pred=body["choices"][0]["message"]["content"]
            gen={"answer":pred,"seconds":time.perf_counter()-start,"tokens":body.get("usage",{}).get("total_tokens",0),**evaluate_answer(pred,q["gold_answer"])}
        except Exception as e:gen={"error":str(e)}
        gold={tuple(x) for x in q["gold_pages"]}
        rows.append({"id":q["id"],"doc":doc,"question":question,"gold_answer":q["gold_answer"],"gold_pages":q["gold_pages"],"sources":keys,"evidence_hit":bool(set(keys)&gold),"generation":gen})
        Path(args.output).write_text(json.dumps({"scope":"Exploratory same 21 questions; stronger Qwen2.5-3B-Instruct and multi-retriever excerpts; no gold evidence used to choose context","completed":len(rows),"rows":rows},indent=2),encoding="utf8")
        print(len(rows),doc,gen.get("answer",gen.get("error","")),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--data",required=True); p.add_argument("--baseline",required=True);p.add_argument("--rerank",required=True);p.add_argument("--output",required=True);p.add_argument("--url",default="http://127.0.0.1:8092/v1"); run(p.parse_args())
