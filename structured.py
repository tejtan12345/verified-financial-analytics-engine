"""Conservative formula route for balance-sheet and cash-flow questions."""
import re
from tools import calculate

NUMBER=r"\(?-?\d[\d,]*(?:\.\d+)?\)?"
def values(line):
    vals=[]
    for x in re.findall(NUMBER,line):
        v=float(x.replace(",","").replace("(","").replace(")",""))
        if x.startswith("("):v=-v
        vals.append(v)
    return vals

def row(text,pattern):
    for line in text.splitlines():
        m=re.match(r"\s*(?:"+pattern+r")\s*(?=\$|[-(\d]|\s)",line,re.I)
        if m:
            nums=values(line[m.end():])
            if len(nums)>=2:return nums[:2]
    return None

def financial_formula(question,pages):
    q=question.lower()
    for p in pages:
        text=p["text"]
        if "quick ratio" in q and "balance sheets" in text.lower():
            cash=row(text,r"cash and cash equivalents")
            short=row(text,r"short-term investments")
            receivables=row(text,r"accounts receivable, net")
            related=row(text,r"receivables from related parties")
            liabilities=row(text,r"total current liabilities")
            if all(x is not None for x in (cash,short,receivables,related,liabilities)) and liabilities[0]>0:
                expr=f"({cash[0]}+{short[0]}+{receivables[0]}+{related[0]})/{liabilities[0]}"
                value=calculate(expr)
                return {"answer":f"Quick ratio: {value:.2f}","value":value,"expression":expr,"doc":p["doc"],"page":p["page"]+1,"status":"calculated"}
        if "cash flow" in q and all(w in q for w in ("operating","investing","financing")) or ("cash flow" in q and all(w in q for w in ("operations","investing","financing"))):
            if "statements of cash flows" not in text.lower() and "statement of cash flows" not in text.lower(): continue
            pattern=r"net cash (?:provided by|used in|provided by \(used in\)|provided by \(used for\)|\(used in\) provided by|used for) "
            rows={key:row(text,pattern+key+r" activities") for key in ("operating","investing","financing")}
            if all(v is not None for v in rows.values()):
                category=max(rows,key=lambda k:rows[k][0])
                return {"answer":category.capitalize()+" activities","values":{k:v[0] for k,v in rows.items()},"doc":p["doc"],"page":p["page"]+1,"status":"calculated"}
    return None

