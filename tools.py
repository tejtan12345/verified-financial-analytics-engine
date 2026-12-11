"""Safe arithmetic and searchable financial-table rows; no model-authored code execution."""
import ast, operator, math, re
OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv}
def calculate(expression):
    if len(expression)>100: raise ValueError("expression too long")
    def visit(node):
        if isinstance(node,ast.Constant) and type(node.value) in (int,float): return float(node.value)
        if isinstance(node,ast.UnaryOp) and type(node.op) in (ast.USub,ast.UAdd):
            return (-1 if isinstance(node.op,ast.USub) else 1)*visit(node.operand)
        if isinstance(node,ast.BinOp) and type(node.op) in OPS:
            return OPS[type(node.op)](visit(node.left),visit(node.right))
        raise ValueError("only basic arithmetic is allowed")
    value=visit(ast.parse(expression,mode="eval").body)
    if not math.isfinite(value): raise ValueError("nonfinite result")
    return value

def table_candidates(question,pages,limit=12):
    """Retrieve numeric lines near query words; text extraction is not table reconstruction."""
    query=set(re.findall(r"[a-z]{3,}",question.lower()))
    rows=[]
    for p in pages:
        lines=p["text"].splitlines()
        for i,line in enumerate(lines):
            context=" ".join(lines[max(0,i-1):i+2])
            if not re.search(r"\d",line): continue
            overlap=len(query&set(re.findall(r"[a-z]{3,}",context.lower())))
            if overlap: rows.append((overlap,p["doc"],p["page"],context))
    rows.sort(key=lambda r:(-r[0],r[1],r[2],r[3]))
    return [{"doc":d,"page":p+1,"text":s} for _,d,p,s in rows[:limit]]
