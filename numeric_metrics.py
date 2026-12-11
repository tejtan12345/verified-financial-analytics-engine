"""Document-grounded deterministic extraction for direct financial amounts and two ratios."""
import re,math
from structured import values
from retrieval_experiment import expand
RULES=[
 ("capital_expenditure",r"capital expenditure amount", "cashflow",r"capital expenditures|capital spending|purchases? of property,? plant and equipment|additions to property,? plant and equipment|purchases? of property and equipment",True),
 ("net_ppe",r"net ppne|net property, plant, and equipment", "balance",r"property,? plant and equipment(?:,| —)? net|property and equipment(?:,| —)? net|net property,? plant and equipment",False),
 ("net_income",r"net income attributable to shareholders \(in", "income",r"net income attributable to (?:shareholders|stockholders|common shareholders)|net income",False),
 ("net_ar",r"net ar \(in","balance",r"accounts receivable,? net|receivables,? net|trade receivables,? net",False),
 ("dividends",r"pay out in cash dividends","cashflow",r"dividends paid|cash dividends paid|payments? of dividends|payment of cash dividends",True),
 ("inventories",r"total amount of inventories","balance",r"inventories|inventory|merchandise inventories",False),
 ("operating_cashflow",r"generate in cash flow from operating activities","cashflow",r"net cash (?:provided by|from|used in) operating activities|cash provided by operating activities",False),
 ("total_assets",r"how much total assets","balance",r"total assets",False),
 ("accounts_payable",r"amount of accounts payable","balance",r"accounts payable",False),
 ("cogs",r"what is the fy\d+ cogs for","income",r"total cost of revenue|cost of revenue|cost of goods sold|cost of sales",True),
 ("current_liabilities",r"total current liabilities \(in","balance",r"total current liabilities",False),
 ("current_assets",r"how much total current assets","balance",r"total current assets",False),
 ("working_capital_ratio",r"working capital ratio","balance",r"",False),
 ("net_working_capital",r"net working capital","balance",r"",False),
]
def route(question):
    return next((rule for rule in RULES if re.search(rule[1],question,re.I)),None)

def section(text,kind):
    # Require an explicit statement heading, not a note or generic financial commentary.
    patterns={"balance":r"(?:consolidated |combined )?(?:balance sheets?|statements? of financial position)",
              "cashflow":r"(?:consolidated |combined )?statements? of cash flows?",
              "income":r"(?:consolidated |combined )?statements? of (?:income|earnings|operations)|(?:consolidated )?(?:income|earnings) statements?"}
    lines=text.splitlines()
    return any(re.fullmatch(patterns[kind],re.sub(r"\s+"," ",l.strip()).replace("Flow s","Flows").replace("Shee t","Sheet"),re.I) for l in lines[:20])

def units(text):
    header=text[:2200].lower()
    # A header may refer to share amounts, but first monetary unit is typically the amount.
    found=re.search(r"(?:\b(?:in|dollars in|amounts in)\s+|\()(thousands|millions|billions)\b",header)
    if found:return {"thousands":.001,"millions":1,"billions":1000}[found[1]]
    return None

def line_values(text,label):
    regex=re.compile(r"^\s*(?:"+label+r")\s*(?:\([A-Za-z&][^)]*\))?\s*(?=\$|[-(\d])",re.I)
    for line in text.splitlines():
        m=regex.match(line)
        if m:
            nums=values(line[m.end():])
            if len(nums)>=2:return nums,line.strip()
    return None

def year_column(text,year):
    for line in text.splitlines()[:25]:
        years=re.findall(r"\b(?:19|20)\d{2}\b",line)
        if 2<=len(years)<=3 and len(set(years))==len(years) and year in years:
            return years.index(year)
    return None

def extract(question,pages,document):
    rule=route(question)
    if not rule:return None
    name,_,kind,label,absolute=rule
    # The benchmark supplies the filing name and period. Require latest-year header explicitly.
    matched=re.search(r"_(\d{4})_",document);year=matched[1] if matched else None
    for p in pages:
        text=p["text"]
        if not section(text,kind) or not year or year not in text[:1800]:continue
        col=year_column(text,year)
        if col is None:continue
        scale=units(text)
        if name in ("working_capital_ratio","net_working_capital"):
            a=line_values(text,r"total current assets");b=line_values(text,r"total current liabilities")
            if not a or not b or col>=len(a[0]) or col>=len(b[0]) or (name=="working_capital_ratio" and b[0][col]==0):continue
            if name=="working_capital_ratio":val=a[0][col]/b[0][col]
            else:
                if scale is None:continue
                val=(a[0][col]-b[0][col])*scale
            evidence=[a[1],b[1]]
        else:
            item=line_values(text,label)
            if not item or scale is None or col>=len(item[0]):continue
            val=item[0][col]*scale
            if absolute:val=abs(val)
            evidence=[item[1]]
        if "usd billions" in question.lower():val/=1000
        return {"metric":name,"value":val,"doc":document,"page":p["page"]+1,"evidence":evidence}
    return None


