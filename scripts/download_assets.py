"""Download pinned public assets outside version control and build the statement DB."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from download_v4_assets import FINQA, ADAPTER, BASE, download
from download_data import BASE as FINANCEBENCH

def fetch(url, path, expected=None):
    path = Path(path)
    if not path.exists():
        download(url, path)
    if expected:
        with path.open('rb') as stream:
            actual = hashlib.file_digest(stream, 'sha256').hexdigest()
        if actual != expected:
            raise ValueError(f'Hash mismatch: {path}')

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--finqa', action='store_true')
    p.add_argument('--financebench', action='store_true')
    p.add_argument('--models', action='store_true')
    p.add_argument('--base-model', action='store_true')
    a = p.parse_args()
    if not any(vars(a).values()): p.error('Choose at least one asset group')
    if a.finqa:
        for split in ('dev', 'test'):
            fetch(f'{FINQA}/dataset/{split}.json', ROOT/'assets'/'finqa'/f'{split}.json')
    if a.models:
        for filename in ('adapter_config.json','adapter_model.safetensors','finqa_split_manifest.json','prompt.json','LICENSE'):
            fetch(f'{ADAPTER}/{filename}', ROOT/'assets'/'adapter'/filename,
                  'a8c9561b4fc6e560a53d5104c0118e5d088fcfbb579b57b8bfb24714c559902b' if filename == 'adapter_model.safetensors' else None)
        base='https://huggingface.co/cross-encoder/ms-marco-MiniLM-L-6-v2/resolve/233902d25c440f23af6f7d6e94d2946bac0bee0a'
        fetch(f'{base}/tokenizer.json', ROOT/'models'/'reranker'/'tokenizer.json')
        fetch(f'{base}/onnx/model_quint8_avx2.onnx', ROOT/'models'/'reranker'/'model.onnx', 'c80a8b34256ea453093d612e3ac48d3d965a0c0a48c7906709af8b8e28461bf9')
    if a.base_model:
        fetch(BASE, ROOT/'assets'/'Qwen3-4B-Q4_K_M.gguf', '7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5')
    if a.financebench:
        from statement_store import ingest_pdfs
        from verified_analytics import FactStore
        data=ROOT/'data'/'financebench'
        fetch(f'{FINANCEBENCH}/data/financebench_open_source.jsonl',data/'questions.jsonl')
        manifest=json.loads((ROOT/'benchmarks'/'statement-final.json').read_text())
        for doc in manifest['ingestion']['documents']:
            name=doc['doc']; fetch(f'{FINANCEBENCH}/pdfs/{name}.pdf',data/f'{name}.pdf')
        print(ingest_pdfs(data,FactStore(ROOT/'data'/'statements.sqlite')))

if __name__=='__main__': main()
