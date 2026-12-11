"""V3 numeric tools. V2 files are intentionally unchanged."""
import re
from structured import values
from numeric_metrics import route,extract,year_column
def select_tool(q):
    low=q.lower()
    if "quick ratio" in low:return "quick_ratio"
    if "cash flow" in low and all(x in low for x in ("investing","financing")) and ("operating" in low or "operations" in low):return "cashflow_compare"
    old=route(q)
    return old[0] if old else "rag"

def rows_for_page(text):
    return [re.sub(r"\s+"," ",line.strip()) for line in text.splitlines() if line.strip()]

def row(text,pattern):
    for line in text.splitlines():
        m=re.match(r"^\s*(?:"+pattern+r")\s*(?:\([A-Za-z][^)]*\))?\s*(?=\$|[-(\d])",line,re.I)
        if m:
            nums=values(line[m.end():])
            if nums:return nums,line.strip()
    return None

def calc(q,pages,doc):
    tool=select_tool(q)
    if tool=="rag":return None
    if tool not in ("quick_ratio","cashflow_compare"):
        return extract(q,pages,doc)
    year=re.search(r"_(\d{4})",doc)
    if not year:return None
    year=year[1]
    for p in pages:
        text=p["text"];header=" ".join(rows_for_page(text)[:25]).lower()
        col=year_column(text,year)
        if col is None:continue
        if tool=="cashflow_compare":
            if not re.search(r"cash flows?|cashflow",header):continue
            found={}
            for category in ("operating","investing","financing"):
                # Require a net cash subtotal, not an individual investment or financing line.
                item=row(text,r"(?:(?:net|total) )?cash(?: flows?)?\s+(?:provided by|used in|from|used for|\(used in\) provided by|provided by \(used in\)|provided by \(used for\)|provided \(used\) by|provided by \(used in\) or used in)\s+"+(r"(?:operating activities|operations)" if category=="operating" else category+r" activities"))
                if item and len(item[0])>col:found[category]=item
            if len(found)==3:
                vals={k:x[0][col] for k,x in found.items()}; category=max(vals,key=vals.get)
                return {"metric":tool,"answer":category.capitalize()+" activities","values":vals,"evidence":[x[1] for x in found.values()],"doc":doc,"page":p["page"]+1}
        else:
            if not re.search(r"consolidated (?:balance sheets?|statements? of financial position)",header):continue
            a=row(text,r"total current assets");b=row(text,r"total current liabilities");inv=row(text,r"inventories(?:, net)?|inventory|merchandise inventories")
            if not inv:
                raw=row(text,r"raw materials and supplies|raw materials")
                finished=row(text,r"work in process and finished goods|finished goods and work in process")
                if raw and finished and len(raw[0])==len(finished[0]):inv=([x+y for x,y in zip(raw[0],finished[0])],raw[1]+"; "+finished[1])
            if not (a and b and inv):continue
            years=re.findall(r"(?<!\d)(?:19|20)\d{2}(?!\d)",q)
            cols=[year_column(text,y) for y in dict.fromkeys(years)] if len(set(years))>=2 else [col]
            if any(c is None or c>=min(len(a[0]),len(b[0]),len(inv[0])) or b[0][c]<=0 for c in cols):continue
            ratios=[(a[0][c]-inv[0][c])/b[0][c] for c in cols]
            if len(ratios)==2:
                pairs=list(zip(dict.fromkeys(years),ratios));pairs.sort()
                old,new=pairs; trend="improved" if new[1]>old[1] else "declined" if new[1]<old[1] else "unchanged"
                answer=f"Quick ratio {trend} from {old[1]:.2f} in {old[0]} to {new[1]:.2f} in {new[0]}."
                return {"metric":tool,"answer":answer,"ratios":dict(pairs),"doc":doc,"page":p["page"]+1,"evidence":[a[1],inv[1],b[1]],"definition":"(current assets minus inventory)/current liabilities"}
            v=ratios[0];return {"metric":tool,"answer":f"Quick ratio: {v:.2f}","value":v,"doc":doc,"page":p["page"]+1,"evidence":[a[1],inv[1],b[1]],"definition":"(current assets minus inventory)/current liabilities"}
    return None

