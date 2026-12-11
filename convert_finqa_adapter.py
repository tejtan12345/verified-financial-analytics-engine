"""Convert this specific Qwen3 PEFT adapter to GGUF without PyTorch.
Uses official llama.cpp GGUF writer; validates shape mapping using the base GGUF.
"""
import argparse,struct,json,numpy as np,re
from pathlib import Path
import gguf
def main():
 p=argparse.ArgumentParser();p.add_argument("--adapter",required=True);p.add_argument("--base",required=True);p.add_argument("--output",required=True);a=p.parse_args()
 root=Path(a.adapter);base=gguf.GGUFReader(a.base)
 bmap={t.name:tuple(int(x) for x in t.shape) for t in base.tensors}
 cfg=json.loads((root/"adapter_config.json").read_text())
 if cfg["base_model_name_or_path"]!="Qwen/Qwen3-4B":raise ValueError("wrong base")
 mapping={"q_proj":"attn_q","k_proj":"attn_k","v_proj":"attn_v","o_proj":"attn_output","gate_proj":"ffn_gate","up_proj":"ffn_up","down_proj":"ffn_down"}
 w=gguf.GGUFWriter(a.output,"qwen3")
 w.add_type("adapter");w.add_string("adapter.type","lora");w.add_float32("adapter.lora.alpha",float(cfg["lora_alpha"]));w.add_name("FinQA Program LoRA by sudiptoHaldar");w.add_file_type(int(gguf.LlamaFileType.MOSTLY_F16))
 count=0
 with (root/"adapter_model.safetensors").open("rb") as f:
    n=struct.unpack("<Q",f.read(8))[0];h=json.loads(f.read(n));offset=8+n
    for key,info in h.items():
        if key=="__metadata__":continue
        m=re.fullmatch(r"base_model\.model\.model\.layers\.(\d+)\.(?:self_attn|mlp)\.(\w+)\.lora_([AB])\.weight",key)
        if not m or m[2] not in mapping or info["dtype"]!="BF16":raise ValueError("unsupported adapter tensor")
        target=f"blk.{m[1]}.{mapping[m[2]]}.weight";shape=tuple(info["shape"])
        if target not in bmap:raise ValueError("missing base tensor")
        expected=bmap[target]
        if not (shape[1]==expected[0] if m[3]=="A" else shape[0]==expected[1]):raise ValueError("shape mismatch")
        f.seek(offset+info["data_offsets"][0]);data=f.read(info["data_offsets"][1]-info["data_offsets"][0])
        arr=(np.frombuffer(data,dtype="<u2").astype(np.uint32)<<16).view(np.float32).reshape(shape).astype(np.float16)
        w.add_tensor(target+".lora_"+m[3].lower(),arr);count+=1
 w.write_header_to_file();w.write_kv_data_to_file();w.write_tensors_to_file();w.close()
 print("converted",count,"tensors; base shapes verified")
if __name__=="__main__":main()
