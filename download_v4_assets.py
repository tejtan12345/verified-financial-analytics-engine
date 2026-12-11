"""Pinned public V4 assets downloader; model weights remain separate from delivered source."""
import argparse,requests
from pathlib import Path
FINQA="https://raw.githubusercontent.com/czyssrs/FinQA/0f16e2867befa6840783e58be38c9efb9229d742"
ADAPTER="https://huggingface.co/sudiptoHaldar/qwen3-4b-finqa-program-qlora/resolve/789ee8536389db3f11402e787dacd068798b0fe4"
BASE="https://huggingface.co/Qwen/Qwen3-4B-GGUF/resolve/bc640142c66e1fdd12af0bd68f40445458f3869b/Qwen3-4B-Q4_K_M.gguf"
def download(url,path):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with requests.get(url,stream=True,timeout=120) as r:
        r.raise_for_status()
        with path.open("wb") as f:
            for data in r.iter_content(1024*1024):f.write(data)
    print(path,path.stat().st_size,flush=True)
def main():
    p=argparse.ArgumentParser();p.add_argument("--destination",default="assets");p.add_argument("--base-model",action="store_true");a=p.parse_args();root=Path(a.destination)
    for split in ("dev","test"):download(f"{FINQA}/dataset/{split}.json",root/"finqa"/f"{split}.json")
    for file in ("adapter_config.json","adapter_model.safetensors","finqa_split_manifest.json","prompt.json","LICENSE"):download(f"{ADAPTER}/{file}",root/"adapter"/file)
    if a.base_model:download(BASE,root/"Qwen3-4B-Q4_K_M.gguf")
if __name__=="__main__":main()
