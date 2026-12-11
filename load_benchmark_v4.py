import argparse,json,time,random,statistics,concurrent.futures
from pathlib import Path
import requests
import numpy as np
def main():
 p=argparse.ArgumentParser();p.add_argument("--url",default="http://127.0.0.1:8000");p.add_argument("--statement-results",required=True);p.add_argument("--output",required=True);p.add_argument("--requests",type=int,default=300);p.add_argument("--concurrency",type=int,default=16);a=p.parse_args()
 rows=json.loads(Path(a.statement_results).read_text())["rows"]
 queries=[{"document":r["result"]["evidence"][0]["doc"],"year":r["result"]["year"],"metric":r["result"]["metric"]} for r in rows if "result" in r and r["correct"]]
 def call(q):
    start=time.perf_counter()
    try:
        r=requests.post(a.url+"/metric",json=q,timeout=30);r.raise_for_status();data=r.json()
        return {"ok":data["status"]=="calculated","cache_hit":data.get("cache_hit"),"client_ms":1000*(time.perf_counter()-start),"server_ms":data.get("latency_ms")}
    except Exception as e:return {"ok":False,"error":str(e),"client_ms":1000*(time.perf_counter()-start)}
 cold=[call(q) for q in queries]
 rng=random.Random(42);work=[rng.choice(queries) for _ in range(a.requests)]
 start=time.perf_counter()
 with concurrent.futures.ThreadPoolExecutor(a.concurrency) as pool:rows=list(pool.map(call,work))
 elapsed=time.perf_counter()-start
 def pct(key):return {f"p{p}":float(np.percentile([r[key] for r in rows if r.get(key) is not None],p)) for p in (50,95,99)}
 result={"scope":"local loopback TCP HTTP load test of cached deterministic metric endpoint on real PDF-derived SQL database, not LLM generation","requests":a.requests,"concurrency":a.concurrency,"successful":sum(r["ok"] for r in rows),"cache_hits":sum(bool(r.get("cache_hit")) for r in rows),"throughput_rps":a.requests/elapsed,"wall_seconds":elapsed,"client_latency_ms":pct("client_ms"),"server_latency_ms":pct("server_ms"),"cold":cold,"rows":rows}
 Path(a.output).write_text(json.dumps(result,indent=2),encoding="utf8");print({k:v for k,v in result.items() if k not in ("rows","cold")})
if __name__=="__main__":main()
