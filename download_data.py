import argparse
from pathlib import Path
import requests
REV="cc39aeb4afdf33909ee1412188bf89035950c2eb"
BASE=f"https://raw.githubusercontent.com/patronus-ai/financebench/{REV}"
DOCS=("AMD_2022_10K","AMERICANEXPRESS_2022_10K","BOEING_2022_10K")
def download(directory):
    directory=Path(directory); directory.mkdir(parents=True,exist_ok=True)
    for remote,local in [("data/financebench_open_source.jsonl","questions.jsonl"),*((f"pdfs/{d}.pdf",f"{d}.pdf") for d in DOCS)]:
        r=requests.get(f"{BASE}/{remote}",timeout=120);r.raise_for_status();(directory/local).write_bytes(r.content)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("directory");download(p.parse_args().directory)
