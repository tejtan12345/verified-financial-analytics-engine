"""One bounded model-planned tool step, with source and arithmetic gates."""
import json,re,time,math
import requests
from tools import calculate,table_candidates
from financial_rag import numeric_values

def valid_citations(ids,count):
    return isinstance(ids,list) and bool(ids) and all(type(i) is int and 1<=i<=count for i in ids)

def verify_operands(expression,pages):
    import ast
    tree=ast.parse(expression,mode="eval")
    operands=[float(n.value) for n in ast.walk(tree) if isinstance(n,ast.Constant) and type(n.value) in (int,float)]
    available=[abs(v) for p in pages for v in numeric_values(p["text"])]
    return bool(operands) and all(abs(x) in (1,100) or any(math.isclose(abs(x),v,rel_tol=1e-8,abs_tol=1e-8) for v in available) for x in operands)

def plan_and_execute(question,pages,url):
    """Model may request bounded arithmetic, otherwise return cited text or abstain."""
    source=[{"id":i,"doc":p["doc"],"page":p["page"]+1,"excerpt":p["text"][:3200]} for i,p in enumerate(pages,1)]
    schema={"type":"object","properties":{"action":{"type":"string","enum":["answer","calculate","abstain"]},"answer":{"type":"string"},"expression":{"type":"string"},"citations":{"type":"array","items":{"type":"integer"}}},"required":["action","answer","expression","citations"]}
    prompt={"question":question,"sources":source,"numeric_lines":table_candidates(question,pages,8)}
    req={"model":"local","messages":[{"role":"system","content":"Choose answer, calculate or abstain. For calculate, provide an arithmetic expression made of numbers copied from cited sources, with no variables. For answer, give concise source-grounded text. Citations are 1-based source IDs. If uncertain abstain. Return JSON only."},{"role":"user","content":json.dumps(prompt,ensure_ascii=False)}],"temperature":0,"max_tokens":180,"response_format":{"type":"json_schema","json_schema":{"name":"financial_plan","schema":schema}}}
    start=time.perf_counter()
    try:
        response=requests.post(url.rstrip("/")+"/chat/completions",json=req,timeout=180);response.raise_for_status();body=response.json()
        plan=json.loads(body["choices"][0]["message"]["content"])
        trace={"seconds":time.perf_counter()-start,"tokens":body.get("usage",{}).get("total_tokens",0),"plan":plan}
        action=plan.get("action")
        if action=="abstain" or not valid_citations(plan.get("citations"),len(pages)):
            return {**trace,"status":"abstain","answer":"ABSTAIN"}
        cited=[pages[n-1] for n in plan["citations"]]
        if action=="calculate":
            expression=plan.get("expression","")
            if not verify_operands(expression,cited):return {**trace,"status":"abstain","answer":"ABSTAIN","reason":"operand missing from cited text"}
            value=calculate(expression)
            return {**trace,"status":"calculated","answer":str(round(value,6)),"expression":expression}
        if action=="answer" and str(plan.get("answer","")).strip():
            return {**trace,"status":"cited_unverified","answer":plan["answer"]}
        return {**trace,"status":"abstain","answer":"ABSTAIN"}
    except Exception as e:return {"status":"abstain","answer":"ABSTAIN","error":type(e).__name__,"seconds":time.perf_counter()-start}

def select_tool(question,pages,url):
    """Model routes among a small enum; deterministic code executes supported tools only."""
    from structured import financial_formula
    schema={"type":"object","properties":{"action":{"type":"string","enum":["financial_formula","rag","abstain"]}},"required":["action"]}
    prompt="Select financial_formula for quick ratio or comparison of three cash flow categories; select rag for other financial questions; abstain if not a financial question. Question: "+question
    req={"model":"local","messages":[{"role":"system","content":"Return JSON with action only."},{"role":"user","content":prompt}],"temperature":0,"max_tokens":60,"response_format":{"type":"json_schema","json_schema":{"name":"route","schema":schema}}}
    start=time.perf_counter()
    try:
        response=requests.post(url.rstrip("/")+"/chat/completions",json=req,timeout=180); response.raise_for_status();body=response.json()
        action=json.loads(body["choices"][0]["message"]["content"])["action"]
        trace={"selected_action":action,"routing_seconds":time.perf_counter()-start,"routing_tokens":body.get("usage",{}).get("total_tokens",0)}
        if action=="financial_formula":
            result=financial_formula(question,pages)
            return {**trace,**result} if result else {**trace,"status":"abstain","answer":"ABSTAIN"}
        if action=="rag":
            return {**trace,**plan_and_execute(question,pages[:3],url)}
        return {**trace,"status":"abstain","answer":"ABSTAIN"}
    except Exception as e: return {"status":"abstain","answer":"ABSTAIN","error":type(e).__name__,"routing_seconds":time.perf_counter()-start}
