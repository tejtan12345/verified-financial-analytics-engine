"""Constrained local-model routing for financial metrics."""
import json,time,requests
from numeric_metrics import RULES
def choose(question,url):
    names=[r[0] for r in RULES]+["abstain"]
    schema={"type":"object","properties":{"metric":{"type":"string","enum":names}},"required":["metric"]}
    prompt="Choose the exact financial metric requested in the question. Allowed IDs: "+", ".join(names)+". net_ppe means net property plant equipment; net_ar means net accounts receivable; cogs means cost of goods sold; operating_cashflow means cash generated from operating activities. Question: "+question
    req={"model":"local","messages":[{"role":"system","content":"Return the metric ID in JSON, no explanation."},{"role":"user","content":prompt}],"temperature":0,"max_tokens":45,"response_format":{"type":"json_schema","json_schema":{"name":"metric_route","schema":schema}}}
    start=time.perf_counter()
    try:
        r=requests.post(url+"/chat/completions",json=req,timeout=120);r.raise_for_status();j=r.json()
        return {"metric":json.loads(j["choices"][0]["message"]["content"])["metric"],"seconds":time.perf_counter()-start,"tokens":j.get("usage",{}).get("total_tokens",0)}
    except Exception as e:return {"metric":"abstain","seconds":time.perf_counter()-start,"error":type(e).__name__}

