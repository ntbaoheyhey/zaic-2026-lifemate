import importlib.metadata,json,sys
from pathlib import Path
from transformers import AutoTokenizer
from completion_dataset import RawCompletionDataset
from r11_cuda_probe import verify_bundle
from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json,timestamp
bundle=Path('/work/bundle');manifest=verify_bundle(bundle)
versions={k:importlib.metadata.version(k) for k in manifest['requirements']}
assert all(versions[k].split('+')[0]==v for k,v in manifest['requirements'].items())
tokenizer=AutoTokenizer.from_pretrained('/work/tokenizer',local_files_only=True,trust_remote_code=False)
rows=read_jsonl(bundle/'pairs.jsonl');ds=RawCompletionDataset(rows,tokenizer,manifest['allowed_sources'],8072)
actual=[]
for row in ds:
 tokens,offset=ds.process(row);actual.append({'id':row['id'],'tokens':len(tokens),'offset':offset,'source_id':row['source_id']})
assert [x['tokens'] for x in actual]==[2743,8068]
assert all(x['source_id'] not in manifest['excluded_sources'] for x in actual)
atomic_json('cpu2-report.json',{'time':timestamp(),'passed':True,'requirements':versions,'pairs':actual,'scope':'Exact private probe bundle, pinned pip, two complete train rows and tokenizer/mask validation; no main model loaded.'})
print(json.dumps({'passed':True,'tokens':[x['tokens'] for x in actual]}))
