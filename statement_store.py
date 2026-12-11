"""Consolidated statement PDF ingestion into normalized, provenance-preserving SQLite facts."""
import re,math,json
from pathlib import Path
from verified_analytics import Fact,FactStore,parse_number
from numeric_metrics import year_column

def clean(s):return re.sub(r"[^a-z0-9]+"," ",s.lower()).strip()
def statement(lines):
    for x in lines[:24]:
        x=clean(x).replace("flow s","flows").replace("shee t","sheet")
        if re.fullmatch(r"(?:consolidated |combined )?(?:balance sheets?|statements? of financial position)",x):return "balance"
        if re.fullmatch(r"(?:consolidated |combined )?statements? of cash flows?",x):return "cashflow"
        if re.fullmatch(r"(?:consolidated |combined )?statements? of (?:income|earnings|operations)|(?:consolidated )?(?:income|earnings) statements?",x):return "income"
    return None

def header_years(lines):
    for line in lines[:30]:
        years=re.findall(r"\b(?:19|20)\d{2}\b",line)
        if 2<=len(years)<=4 and len(set(years))==len(years):return [int(y) for y in years]
    return []
def multiplier(text):
    m=re.search(r"(?:\b(?:in|dollars in|amounts in)\s+|\()(thousands|millions|billions)\b|\$ in (thousands|millions|billions)",text[:2400],re.I)
    if not m:return None
    return {"thousands":1000,"millions":1000000,"billions":1000000000}[(m[1] or m[2]).lower()]

def parse_row(line,years):
    chunks=[x.strip() for x in re.split(r"\s{2,}",line.strip()) if x.strip()]
    if len(chunks)<2:return None
    label=chunks[0]
    if not re.search("[a-zA-Z]",label) or len(label)>250:return None
    rest=[]
    for x in chunks[1:]:
        if x=="$":continue
        n=parse_number(x)
        if n:rest.append((x,n))
        else:
            # Some PDFs group columns inside a single layout span.
            pieces=re.findall(r"\(?[-+]?\s*\$?\s*\d[\d,]*(?:\.\d+)?\s*%?\)?|[—–]",x)
            if not pieces or re.search(r"[A-Za-z]",x):return None
            for s in pieces:
                n=parse_number(s.strip())
                rest.append((s.strip(),n))
    if len(rest)!=len(years):return None
    return label,rest

def parse_pdf_page(doc,page,text):
    lines=[x for x in text.splitlines() if x.strip()]
    kind=statement(lines);years=header_years(lines);scale=multiplier(text)
    if kind and any("consolidated" in clean(l) and statement([l])==kind for l in lines[:24]):
        issuer=re.sub(r"[^a-z0-9]","",doc.split("_")[0].lower())
        header=re.sub(r"[^a-z0-9]",""," ".join(lines[:8]).lower())
        kind=kind+("_issuer" if issuer and issuer in header else "_consolidated")
    if not kind or not years or not scale:return []
    out=[]
    for idx,line in enumerate(lines):
        parsed=parse_row(line,years)
        if not parsed:continue
        label,nums=parsed
        for j,(raw,n) in enumerate(nums):
            if n is None:continue
            v,pct=n
            # Header scale applies to dollar amounts, not rates or per-share values.
            unit=1 if pct or re.search(r"per share|per common share",label,re.I) else scale
            out.append(Fact(id=f"p{page}r{idx}c{j}",doc=doc,source=kind,label=label,raw=raw,value=v,percent=pct,year=years[j],unit_multiplier=unit,page=page+1))
    return out

def ingest_pdfs(data,store):
    import pymupdf
    count=0;docs=[]
    for file in sorted(Path(data).glob("*.pdf")):
        facts=[]
        with pymupdf.open(file) as pdf:
            for p in pdf:facts.extend(parse_pdf_page(file.stem,p.number,p.get_text(sort=True)))
        store.put(facts);count+=len(facts);docs.append({"doc":file.stem,"facts":len(facts)})
        print(file.stem,len(facts),flush=True)
    return {"facts":count,"documents":docs}

# Aliases define exact financial concepts, not arbitrary substring matches.
ALIASES={
 "revenue":("income",r"(?:total )?(?:net )?(?:revenue[s]?|sales)"),
 "net_income":("income",r"net (?:income|earnings)(?: attributable to (?:shareholders|stockholders|common shareholders))?"),
 "operating_income":("income",r"(?:income|profit|earnings) from operations|operating (?:income|profit|earnings)"),
 "cogs":("income",r"(?:total )?cost of (?:revenue[s]?|goods sold|sales)"),
 "gross_profit":("income",r"gross profit"),
 "assets":("balance",r"total assets"),
 "current_assets":("balance",r"total current assets"),
 "current_liabilities":("balance",r"total current liabilities"),
 "liabilities":("balance",r"total liabilities"),
 "equity":("balance",r"total (?:shareholders|stockholders|shareholder s|stockholder s) equity|total equity"),
 "net_ar":("balance",r"(?:trade |accounts )?receivables?(?: net)?(?: of allowances? .*)?"),
 "inventories":("balance",r"(?:merchandise )?inventor(?:y|ies)(?: net)?"),
 "accounts_payable":("balance",r"accounts payable|trade payables"),
 "net_ppe":("balance",r"property plant and equipment net|property and equipment net|net property plant and equipment"),
 "operating_cashflow":("cashflow",r"(?:(?:net|total) )?cash(?: flows?)? (?:provided by|used in|from|provided used by) (?:operating activities|operations)"),
 "capital_expenditure":("cashflow",r"capital expenditures|capital spending|purchases? of property plant and equipment(?: pp e)?|additions to property plant and equipment|purchases? of property and equipment"),
 "dividends":("cashflow",r"(?:cash )?dividends paid|payments? of (?:cash )?dividends|payment of cash dividends"),
 "depreciation":("cashflow",r"depreciation and amortization"),
 "interest":("income",r"interest expense")
}
def lookup(store,doc,year,key):
    kind,pattern=ALIASES[key]
    matches=[f for f in store.get(doc) if f.year==year and f.source in (kind,kind+"_consolidated",kind+"_issuer") and re.fullmatch(pattern,clean(f.label))]
    if not matches:raise ValueError(f"missing {key} {year}")
    issuer=[f for f in matches if f.source==kind+"_issuer"]
    consolidated=[f for f in matches if f.source==kind+"_consolidated"]
    if issuer:matches=issuer
    elif consolidated:matches=consolidated
    # Reject discordant values across independently identified statement rows.
    vals={round(f.value*f.unit_multiplier,5) for f in matches}
    if len(vals)!=1:raise ValueError(f"ambiguous {key} {year}")
    f=matches[0]
    return f.value*f.unit_multiplier,f

def metric(store,doc,year,name):
    ev=[]
    def get(k,y=year):
        v,f=lookup(store,doc,y,k);ev.append(f.model_dump());return v
    unit="USD"
    if name=="total_assets":name="assets"
    if name in ALIASES:
        v=get(name);v=abs(v) if name in ("cogs","capital_expenditure","dividends") else v
    elif name=="working_capital_ratio":v=get("current_assets")/get("current_liabilities");unit="ratio"
    elif name=="net_working_capital":v=get("current_assets")-get("current_liabilities")
    elif name=="quick_ratio":v=(get("current_assets")-get("inventories"))/get("current_liabilities");unit="ratio"
    elif name=="free_cashflow":v=get("operating_cashflow")-abs(get("capital_expenditure"))
    elif name=="revenue_growth":v=(get("revenue")/get("revenue",year-1)-1)*100;unit="percent"
    elif name=="gross_margin":v=get("gross_profit")/get("revenue")*100;unit="percent"
    elif name=="operating_margin":v=get("operating_income")/get("revenue")*100;unit="percent"
    elif name=="net_margin":v=get("net_income")/get("revenue")*100;unit="percent"
    elif name=="roa":v=get("net_income")/((get("assets")+get("assets",year-1))/2)*100;unit="percent"
    elif name=="roe":v=get("net_income")/((get("equity")+get("equity",year-1))/2)*100;unit="percent"
    elif name=="asset_turnover":v=get("revenue")/((get("assets")+get("assets",year-1))/2);unit="ratio"
    elif name=="inventory_turnover":v=abs(get("cogs"))/((get("inventories")+get("inventories",year-1))/2);unit="ratio"
    elif name=="debt_ratio":v=get("liabilities")/get("assets");unit="ratio"
    elif name=="interest_coverage":v=get("operating_income")/abs(get("interest"));unit="ratio"
    elif name=="ebitda":v=get("operating_income")+get("depreciation")
    else:raise ValueError("unsupported metric")
    if not math.isfinite(v):raise ValueError("nonfinite")
    return {"metric":name,"year":year,"value":v,"unit":unit,"evidence":ev}


