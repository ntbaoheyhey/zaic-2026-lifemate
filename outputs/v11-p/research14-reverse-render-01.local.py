import copy,hashlib,json,sys
from pathlib import Path
from types import SimpleNamespace
sys.path[:0]=['src','scripts']
from transformers import AutoTokenizer
from diagnose_v10 import selected
from lifemate.data import make_input,tools_from_catalog,read_jsonl
from lifemate.fewshot import FewShotBackend,inject
from lifemate.native_agent import build_messages
from lifemate.run_io import atomic_json
plan_path=Path('research/lifemate/v11-p-research14-plan.json');plan=json.loads(plan_path.read_text())
out=Path('outputs/v11-p/research14-reverse-render-01.json');assert not out.exists()
root=Path('../../../Downloads/train+public_test');rows=selected(root,'train-heldout');catalog=tools_from_catalog(root,'train');transcripts=json.loads(Path('outputs/p4-train-asr-01/transcripts.json').read_text())
prior=json.loads(Path('outputs/v11-p/research12-mmr-quota-heldout-01.json').read_text());recorded={r['id']:r for r in prior['details'] if r['arm']=='BM25'}
examples={r['id']:r for r in read_jsonl('outputs/e5-fewshot-bank-v4-02/examples.jsonl')};assert not set(examples)&set(recorded)
tokenizer=AutoTokenizer.from_pretrained('models/v10-d-main-4bit',local_files_only=True)
stub=SimpleNamespace(tokenizer=tokenizer,context_limit=16384)
backend=object.__new__(FewShotBackend);backend.backend=stub
counts={'queries':0,'token_count_equal':0,'input_unchanged':0,'internal_order_preserved':0,'call_ids_unique':0};details=[]
for row in rows:
 for mode in ['gold','audio']:
  if mode not in recorded[row['id']]:continue
  item=make_input(row,'train',transcripts if mode=='audio' else None);messages=build_messages(item)
  allowed={n for app in item['context']['installed_apps'].values() for n in app['tools']}|{'sys.ask_missing_info'}
  tools=[{'type':'function','function':{k:catalog[n][k] for k in ('name','description','parameters','returns') if k in catalog[n]}} for n in sorted(allowed) if n in catalog]
  ids=recorded[row['id']][mode]['ids'];chosen=[examples[rid] for rid in ids];old=copy.deepcopy((messages,chosen))
  control=inject(messages,chosen);candidate=inject(messages,list(reversed(chosen)))
  a,b=backend.token_count(control,tools),backend.token_count(candidate,tools)
  unique=[];cursor=1;preserved=True
  for i,example in enumerate(reversed(chosen)):
   block=copy.deepcopy(example['messages'])
   for m in block:
    for call in m.get('tool_calls',[]):
     if 'id' in call:call['id']=f"demo_{i}_{call['id']}";unique.append(call['id'])
    if 'tool_call_id' in m:m['tool_call_id']=f"demo_{i}_{m['tool_call_id']}"
   preserved &= candidate[cursor:cursor+len(block)]==block;cursor+=len(block)
  same=(messages,chosen)==old
  counts['queries']+=1;counts['token_count_equal']+=a==b;counts['input_unchanged']+=same;counts['internal_order_preserved']+=preserved;counts['call_ids_unique']+=len(unique)==len(set(unique))
  details.append({'id':row['id'],'mode':mode,'original_ids':ids,'rendered_ids':list(reversed(ids)),'token_delta':b-a})
assert counts['queries']==299
report={'plan':str(plan_path),'plan_sha256':hashlib.sha256(plan_path.read_bytes()).hexdigest(),'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'partition':'train-heldout','model_loaded':False,'counts':counts,'cpu_pass':all(v==299 for v in counts.values()),'details':details,'decision':'queue-after-P2-P3-P4-MMR' if all(v==299 for v in counts.values()) else 'reject-isolation-check','limitation':'Static rendering of frozen first-turn selections only; future wrapper must preserve original priority under context truncation. No quality evidence.'}
atomic_json(out,report);print(json.dumps({k:v for k,v in report.items() if k!='details'}))
