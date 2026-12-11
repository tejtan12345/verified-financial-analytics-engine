"""Chunk retrieval with cross-encoder reranking, independent of gold evidence."""
import argparse,json,time
from pathlib import Path
import numpy as np
from financial_rag import Index,ingest,embeddings
from retrieval_experiment import expand

def chunks(pages,size=180,step=120):
    result=[]
    for page in pages:
        words=page["text"].split()
        for start in range(0,len(words),step):
            result.append({**page,"text":" ".join(words[start:start+size])})
            if start+size>=len(words): break
    return result

def reranker(directory):
    import onnxruntime as ort
    from tokenizers import Tokenizer
    directory=Path(directory); tok=Tokenizer.from_file(str(directory/"tokenizer.json"))
    tok.enable_truncation(max_length=384);tok.enable_padding()
    opts=ort.SessionOptions();opts.intra_op_num_threads=2
    sess=ort.InferenceSession(str(directory/"model.onnx"),sess_options=opts,providers=["CPUExecutionProvider"])
    def score(question,texts):
        values=[]
        for start in range(0,len(texts),12):
            batch=tok.encode_batch([(question,t) for t in texts[start:start+12]])
            data={"input_ids":np.array([b.ids for b in batch],dtype=np.int64),"attention_mask":np.array([b.attention_mask for b in batch],dtype=np.int64),"token_type_ids":np.array([b.type_ids for b in batch],dtype=np.int64)}
            values.extend(sess.run(None,{i.name:data[i.name] for i in sess.get_inputs()})[0].reshape(-1).tolist())
        return values
    return score

def rank(index,question,doc,score,mode="rerank"):
    pool=index.rank(question,doc,"hybrid",40)
    if mode=="rerank":
        relevance=score(question,[index.pages[i]["text"] for i in pool])
        pool=[i for _,i in sorted(zip(relevance,pool),key=lambda t:-t[0])]
    result=[];seen=set()
    for i in pool:
        p=index.pages[i]; key=(p["doc"],p["page"])
        if key not in seen: result.append(key);seen.add(key)
    return result[:10]

def main():
    p=argparse.ArgumentParser();p.add_argument("--data",required=True);p.add_argument("--embeddings",required=True);p.add_argument("--reranker",required=True);p.add_argument("--output",required=True);args=p.parse_args()
    root=Path(args.data)
    started=time.perf_counter(); pages=ingest(root); passages=chunks(pages); index=Index(passages,embeddings(args.embeddings)); score=reranker(args.reranker); prep=time.perf_counter()-started
    docs={p["doc"] for p in pages}; rows=[]
    for q in map(json.loads,(root/"questions.jsonl").read_text(encoding="utf8").splitlines()):
        if q["doc_name"] not in docs:continue
        gold={(e.get("doc_name",e.get("evidence_doc_name",q["doc_name"])),e["evidence_page_num"]) for e in q["evidence"]}
        row={"id":q["financebench_id"],"doc":q["doc_name"],"modes":{}}
        for mode in ("hybrid","rerank"):
            start=time.perf_counter(); found=rank(index,q["question"],q["doc_name"],score,mode)
            hits=[n for n,p in enumerate(found,1) if p in gold]
            row["modes"][mode]={"pages":found,"hit_at_3":bool(hits and hits[0]<=3),"hit_at_10":bool(hits),"mrr":1/hits[0] if hits else 0,"recall_at_10":len(set(found)&gold)/len(gold),"seconds":time.perf_counter()-start}
        rows.append(row)
        summary={mode:{key:sum(r["modes"][mode][key] for r in rows)/len(rows) for key in ("hit_at_3","hit_at_10","recall_at_10","mrr","seconds")} for mode in ("hybrid","rerank")}
        Path(args.output).write_text(json.dumps({"scope":"known-document FinanceBench; exploratory improvement","pages":len(pages),"chunks":len(passages),"index_seconds":prep,"completed":len(rows),"summary":summary,"rows":rows},indent=2),encoding="utf8")
        print(len(rows),row["doc"],row["modes"]["rerank"]["hit_at_10"],flush=True)
if __name__=="__main__":main()
