import importlib.metadata as metadata
import json
from pathlib import Path
from transformers import AutoTokenizer
from test_native_agent import NativeBackend,xml
from r11_generate_cuda import generate_task,verify_bundle
from lifemate.data import read_jsonl,load_runtime
from lifemate.evaluate import evaluate_train
from lifemate.fewshot import FewShotBank
from lifemate.run_io import atomic_json,timestamp
bundle=Path('../bundle')
manifest,tasks,catalog=verify_bundle(bundle)
versions={n:metadata.version(n) for n in ('torch','transformers','accelerate','safetensors','huggingface-hub','flash-linear-attention','fla-core')}
for requirement in manifest['requirements']:
 name,expected=requirement.split('==');assert versions[name].split('+')[0]==expected,(name,versions[name],expected)
raw={r['id']:r for r in read_jsonl('../gold/train.jsonl') if r['id'] in manifest['ids']}
root=bundle/'data';runtime=load_runtime(root,'train')
tokenizer=AutoTokenizer.from_pretrained('../tokenizer',local_files_only=True,trust_remote_code=False)
bank=FewShotBank(bundle/'bank',bundle/'splits.json')
results=[]
for task in tasks[::4][:2]:
 sid=task['source_id'];row=raw[sid]
 backend=NativeBackend([*[xml(c['name'],**c.get('arguments',{})) for c in row['label']['tool_calls']],''])
 backend.start_sample=lambda:None
 backend.tokenizer=tokenizer;backend.context_limit=16384
 result=generate_task(task,root,runtime,catalog,backend,bank)
 metric=evaluate_train([row],[{'id':sid,**result['prediction']}],catalog,runtime,root,traces={sid:result['trace']})['details'][0]
 assert metric['hash_valid'] and metric['score_with_recorded_timeouts']==1 and not metric['execution_error'],metric
 results.append({'id':sid,'calls':len(result['prediction']['tool_calls']),'hash_valid':True,'score':metric['score_with_recorded_timeouts']})
atomic_json('cpu2-report.json',{'time':timestamp(),'passed':True,'samples':results,'requirements':versions,'bundle_sha256':__import__('r11_rationalize').digest(bundle/'generation.json'),'model_loaded':False,'scope':'Exact pinned Docker pip; fixture completions from local gold only, actual ToolEnv and production generation_task. No model or quality measurement.'})
print(json.dumps({'passed':True,'samples':len(results),'requirements':versions}))
