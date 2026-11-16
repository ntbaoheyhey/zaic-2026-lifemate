"""Local training-only fixture test; never a model yield or Kaggle preflight."""
import json
from pathlib import Path
from transformers import AutoTokenizer
from test_native_agent import NativeBackend
from r11_expansion_protocol import TaskToolHint,task_records,training_ids
from r11_rationalize import digest
from lifemate.data import load_runtime,read_jsonl,tools_from_catalog
from lifemate.evaluate import evaluate_train
from lifemate.fewshot import FewShotBank
from lifemate.pipeline import run_sample
from lifemate.run_io import atomic_json,timestamp
def native_call(call):
 parts=['<tool_call>', '<function='+call['name']+'>']
 for key,value in call.get('arguments',{}).items():
  rendered=json.dumps(value,ensure_ascii=False) if not isinstance(value,str) else value
  parts.extend(['<parameter='+key+'>',rendered,'</parameter>'])
 return '\n'.join([*parts,'</function>','</tool_call>'])
root=Path('data')
out=Path('outputs/v11-r3-expansion-protocol-cpu2-03.json')
assert not out.exists()
paths=[Path(p) for p in ['outputs/splits.json','outputs/p4-training-partition-01/manifest.json','outputs/v8-r-agent-heldout-150-01/manifest.json']]
allowed=training_ids(*(json.loads(p.read_text()) for p in paths))
ids=['train_0623','train_0036']
assert set(ids)<=set(allowed)
raw={r['id']:r for r in read_jsonl(root/'train/train.jsonl') if r['id'] in ids}
catalog=tools_from_catalog(root,'train')
runtime=load_runtime(root,'train')
tokenizer=AutoTokenizer.from_pretrained('models/v10-d-main-4bit',local_files_only=True,trust_remote_code=False)
bank=FewShotBank('outputs/e5-fewshot-bank-v4-02')
tasks=task_records(list(raw.values()),ids,catalog)
observed=[]
for task in [tasks[0],tasks[4]]:
 sid=task['source_id'];row=raw[sid]
 backend=NativeBackend([*[native_call(c) for c in row['label']['tool_calls']],''])
 backend.tokenizer=tokenizer
 env=runtime.ToolEnv('train',sid,root=root)
 prediction,trace,_=run_sample(task['sample'],'train',root,catalog,env,backend,timeout=30,max_steps=10,max_tokens=256,controller='native',block_repeated_calls=True,min_generation_seconds=3,fewshot_bank=bank,fewshot_token_budget=2048,tool_filter=TaskToolHint(task,catalog),tool_filter_mode='oracle-training-only')
 assert prediction['tool_calls']==env.get_tool_calls() and prediction['state_hash']==env.get_state_hash()
 metric=evaluate_train([row],[{'id':sid,**prediction}],catalog,runtime,root,traces={sid:trace})['details'][0]
 atomic_json(Path('outputs/v11-r3-expansion-protocol-cpu2-03-'+sid+'-diagnostic.json'),{'metric':metric,'trace':trace,'prediction':prediction})
 print(json.dumps({'id':sid,'metric':metric,'trace_keys':list(trace)}),flush=True)
 assert metric['hash_valid'] and metric['score_with_recorded_timeouts']==1 and not metric['execution_error']
 observed.append({'id':sid,'trial':task['trial'],'actual_calls':len(env.get_tool_calls()),'hash_valid':metric['hash_valid'],'score':metric['score_with_recorded_timeouts'],'input_label_free':set(task['sample'])=={'id','audio','audio_text','context','history'},'hint_names_only':all(isinstance(n,str) for n in task['tool_names'])})
atomic_json(out,{'time':timestamp(),'samples':observed,'tasks_checked':len(tasks),'train_pool':len(allowed),'passed':True,'model_loaded':False,'scope':'CPU2 fixture completions from local train gold only;2actualToolEnv instances. Not expansion authorization,model data yield,Kaggle requirements smoke or source-access/preflight proof.','input_sha256':{str(p):digest(p) for p in [*paths,Path(__file__),Path('scripts/r11_expansion_protocol.py')]}})
print(json.dumps({'passed':True,'samples':len(observed),'tasks':len(tasks),'pool':len(allowed)}))
