"""Attributed finance-specialized planner and safe FinQA DSL executor."""
import math,json,re,time,operator
from pathlib import Path
from collections import Counter
import requests
from verified_analytics import Fact,FactStore,terms
PROMPT=json.loads((Path(__file__).parent/"adapter-prompt.json").read_text(encoding="utf8"))
NUMBER=re.compile(r"(?<![\w.])\(?[-+]?\s*\$?\s*(?:\d[\d,]*(?:\.\d+)?|\.\d+)\s*%?\)?")
CONST={str(n):float(n) for n in (0,1,2,3,4,5,6,7,8,9,10,12,100,1000,10000,100000,1000000,1000000000,365,360)}
CONST["m1"]=-1.0
OPS={"add":operator.add,"subtract":operator.sub,"multiply":operator.mul,"divide":operator.truediv,"exp":operator.pow,"greater":operator.gt}
AGG={"table_sum":sum,"table_average":lambda x:sum(x)/len(x),"table_min":min,"table_max":max}
def number(raw):
    s=str(raw).strip().replace("$","").replace(",","").replace(" ","")
    neg=s.startswith("(") and s.endswith(")")
    if neg:s=s[1:-1]
    percent=s.endswith("%")
    if percent:s=s[:-1]
    if not re.fullmatch(r"[-+]?(?:\d+(?:\.\d+)?|\.\d+)",s):return None
    value=float(s)
    if neg:value=-abs(value)
    return value,percent
def source_facts(item,selected):
    facts=[];table=item["table"];doc=item["id"]
    for i,row in enumerate(table):
        for j,cell in enumerate(row):
            n=number(cell)
            if n is None:continue
            facts.append(Fact(id=f"r{i}c{j}",source=f"table_{i}",label=f"{row[0]} | {table[0][j] if j<len(table[0]) else ''}",raw=str(cell),value=n[0],percent=n[1],doc=doc))
    for id,text in [*selected,("question",item["question"])]:
        for i,m in enumerate(NUMBER.finditer(text)):
            raw=m.group(0).strip();n=number(raw)
            if n is not None:facts.append(Fact(id=f"{id}_{i}",source=id,label=text,raw=raw,value=n[0],percent=n[1],doc=doc))
    return facts
def select_text(item,rerank=None):
    q=item["question"];qt=terms(q)
    lines=[(f"pre_{i}",s) for i,s in enumerate(item["pre_text"])]+[(f"post_{i}",s) for i,s in enumerate(item["post_text"])]
    # BM25-like IDF scoring; preserve raw text and no annotated evidence fields.
    df=Counter(t for _,s in lines for t in terms(s));n=len(lines)
    ranked=sorted(lines,key=lambda p:-sum(math.log1p((n-df[t]+.5)/(df[t]+.5)) for t in qt&terms(p[1])))
    pool=ranked[:15]
    if rerank and pool:
        scores=rerank(q,[s for _,s in pool]);pool=[p for _,p in sorted(zip(scores,pool),key=lambda x:-x[0])]
    return pool[:5]
def prompt_user(item,selected):
    rows=["| "+" | ".join(re.sub(r"\s*[\r\n]+\s*"," ",str(c)).replace("|","\\|").strip() for c in row)+" |" for row in item["table"]]
    if rows:rows.insert(1,"|"+"---|"*len(item["table"][0]))
    context="\n".join("- "+re.sub(r"\s*[\r\n]+\s*"," ",s).strip() for _,s in selected) or "(none)"
    return "Context:\n"+context+"\n\nTable:\n"+"\n".join(rows)+"\n\nQuestion: "+item["question"]
def execute(program,item,facts):
    if len(program)>500:raise ValueError("program too long")
    steps=re.split(r"\)\s*,\s*(?=[a-z_]+\()",program.strip())
    if not 1<=len(steps)<=8:raise ValueError("step limit")
    results=[];evidence={};trace=[]
    def find_arg(arg):
        arg=arg.strip()
        if re.fullmatch(r"#\d+",arg):
            i=int(arg[1:])
            if i>=len(results) or isinstance(results[i],str):raise ValueError("invalid step reference")
            return results[i]
        if arg.startswith("const_") and arg[6:] in CONST:return CONST[arg[6:]]
        n=number(arg)
        if n is None:raise ValueError("invalid operand")
        v=n[0]/100 if n[1] else n[0]
        matches=[]
        for f in facts:
            candidate=f.value/100 if f.percent else f.value
            if math.isclose(candidate,v,rel_tol=1e-9,abs_tol=1e-9) or (f.percent and math.isclose(f.value,v,rel_tol=1e-9,abs_tol=1e-9)):
                matches.append((f,"exact_or_percent_scale"))
            elif f.value!=0 and math.isclose(abs(f.value),abs(v),rel_tol=1e-9,abs_tol=1e-9):
                matches.append((f,"explicit_sign_transform"))
        if not matches:raise ValueError("operand not present in supplied evidence: "+arg)
        for f,mode in matches:evidence[f.id]={**f.model_dump(),"match":mode}
        return v
    for step in steps:
        m=re.fullmatch(r"([a-z_]+)\((.*)\)?",step.strip().removesuffix(")"))
        if not m:raise ValueError("invalid DSL step")
        op,args=m.groups()
        if "," not in args:raise ValueError("missing operands")
        a,b=[x.strip() for x in args.rsplit(",",1)]
        if op in AGG:
            if b.lower()!="none":raise ValueError("table op second arg must be none")
            row_ids=[i for i,r in enumerate(item["table"]) if str(r[0]).strip().lower()==a.lower()]
            if len(row_ids)!=1:raise ValueError("ambiguous table row")
            i=row_ids[0];nums=[]
            for j,cell in enumerate(item["table"][i][1:],1):
                n=number(cell)
                if n is None:raise ValueError("nonnumeric table cell")
                nums.append(n[0]/100 if n[1] else n[0])
                fid=f"r{i}c{j}"
                for f in facts:
                    if f.id==fid:evidence[f.id]={**f.model_dump(),"match":"table_row"}
            if not nums:raise ValueError("empty row")
            v=AGG[op](nums)
        elif op in OPS:
            x,y=find_arg(a),find_arg(b)
            if op=="exp" and (abs(y)>8 or abs(x)>1e12):raise ValueError("exponent limit")
            v=OPS[op](x,y)
            if op=="greater":v="yes" if v else "no"
        else:raise ValueError("unknown operation")
        if not isinstance(v,str) and (not isinstance(v,(int,float)) or not math.isfinite(v) or abs(v)>1e18):raise ValueError("nonfinite")
        results.append(v);trace.append({"operation":op,"args":[a,b],"value":v})
    if not evidence:raise ValueError("no grounded operands")
    return {"value":results[-1],"evidence":list(evidence.values()),"trace":trace}
def generate(item,url,rerank=None,store=None):
    start=time.perf_counter();selected=select_text(item,rerank);facts=source_facts(item,selected)
    if store:store.put(facts)
    payload={"model":"local","messages":[{"role":"system","content":PROMPT["system"]},{"role":"user","content":prompt_user(item,selected)}],"temperature":0,"max_tokens":192}
    result={"status":"abstain","selected_text":[i for i,_ in selected]}
    try:
        r=requests.post(url.rstrip("/")+"/chat/completions",json=payload,timeout=120);r.raise_for_status();body=r.json();raw=body["choices"][0]["message"]["content"]
        result.update({"raw_model":raw,"tokens":body.get("usage",{}).get("total_tokens",0)})
        m=re.search(r"PROGRAM:\s*([^\r\n]+)",raw,re.I)
        if not m:raise ValueError("model did not provide program")
        program=m[1].strip();result["program"]=program
        out=execute(program,item,facts)
        result.update({"status":"calculated",**out})
    except Exception as e:result["reason"]=str(e)
    result["seconds"]=time.perf_counter()-start
    return result

