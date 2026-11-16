import importlib.metadata, json
from pathlib import Path
from transformers import AutoTokenizer
from completion_dataset import RawCompletionDataset
from r11_run_cuda_pilot import verify_bundle
from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json, timestamp
bundle=Path('/work/repo/outputs/kaggle/v11-r5-cuda-pilot-01/payload')
manifest=verify_bundle(bundle)
versions={k:importlib.metadata.version(k) for k in manifest['requirements']}
assert all(versions[k].split('+')[0]==v for k,v in manifest['requirements'].items())
rows=read_jsonl(bundle/'pairs.jsonl')
selected=[min(rows,key=lambda r:r['total_tokens']),max(rows,key=lambda r:r['total_tokens'])]
tokenizer=AutoTokenizer.from_pretrained('/work/tokenizer',local_files_only=True,trust_remote_code=False)
ds=RawCompletionDataset(selected,tokenizer,manifest['allowed_sources'],8072)
actual=[]
for row in ds:
 tokens,offset=ds.process(row);actual.append({'id':row['id'],'tokens':len(tokens),'offset':offset,'source_id':row['source_id']})
assert [x['tokens'] for x in actual]==[2743,8068]
assert all(x['source_id'] not in manifest['excluded_sources'] for x in actual)
atomic_json('/work/output/report.json',{'time':timestamp(),'passed':True,'requirements':versions,'pairs':actual,'full_bundle_verified':True,'scope':'Pinned complete pilot bundle, unchanged recipe and CUDA gate, two actual complete train pairs/tokenizer/masks. Actual reduced Qwen training separately tested in same pinned runtime.'})
print(json.dumps({'passed':True,'tokens':[x['tokens'] for x in actual]}))
