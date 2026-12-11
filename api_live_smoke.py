"""Real model + actual full annual filing API smoke check (without dense index for numeric route)."""
import argparse,json
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
import pymupdf
from financial_rag import Index
from api import app
def main():
    p=argparse.ArgumentParser();p.add_argument("--pdf",required=True);p.add_argument("--output",required=True);a=p.parse_args()
    pdf=Path(a.pdf); pages=[]
    with pymupdf.open(pdf) as doc:
        for page in doc:
            text=page.get_text(sort=True).strip()
            if text:pages.append({"doc":pdf.stem,"page":page.number,"text":text})
    question="What is Amazon's FY2019 net income attributable to shareholders (in USD millions)?"
    with patch("api.index",return_value=Index(pages)):
        r=TestClient(app).post("/agent",json={"question":question,"document":pdf.stem})
    result={"scope":"actual full-PDF parsing, live local model routing and FastAPI test client; lexical index injection bypasses unrelated embedding preparation","http_status":r.status_code,"result":r.json(),"question":question,"indexed_pages":len(pages)}
    Path(a.output).write_text(json.dumps(result,indent=2),encoding="utf8");print(json.dumps(result,indent=2))
if __name__=="__main__":main()
