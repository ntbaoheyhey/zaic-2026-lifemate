import copy,hashlib,json,sys,time
from pathlib import Path
from types import SimpleNamespace
sys.path[:0]=['src','scripts']
from transformers import AutoTokenizer
from diagnose_v10 import selected
from lifemate.data import make_input,tools_from_catalog
from lifemate.fewshot import inject
from lifemate.native_agent import build_messages
from lifemate.run_io import atomic_json
from p11_reverse_fewshot import ReverseBank,ReverseBackend
plan_path=Path('research/lifemate/v11-p-research14-plan.json')
out=Path('outputs/v11-p/research14-reverse-integration-01.json');assert not out.exists()
root=Path('../../../Downloads/train+public_test');rows=selected(root,'train-heldout');catalog=tools_from_catalog(root,'train')
transcripts=json.loads(Path('outputs/p4-train-asr-01/transcripts.json').read_text())
prior=json.loads(Path('outputs/v11-p/research14-reverse-render-01.json').read_text())
recorded={(r['id'],r['mode']):r for r in prior['details']}
bank=ReverseBank('outputs/e5-fewshot-bank-v4-02');examples={r['id']:r for r in bank.examples}
assert not set(examples)&{r['id'] for r in rows}
tokenizer=AutoTokenizer.from_pretrained('models/v10-d-main-4bit',local_files_only=True)
counts={'queries':0,'selection_matches':0,'render_matches':0,'token_count_equal':0,'input_unchanged':0,'single_backend_call':0};details=[]
for index,row in enumerate(rows,1):
 for mode in ['gold','audio']:
  key=(row['id'],mode)
  if key not in recorded:continue
  item=make_input(row,'train',transcripts if mode=='audio' else None);messages=build_messages(item)
  allowed={n for app in item['context']['installed_apps'].values() for n in app['tools']}|{'sys.ask_missing_info'}
  tools=[{'type':'function','function':{k:catalog[n][k] for k in ('name','description','parameters','returns') if k in catalog[n]}} for n in sorted(allowed) if n in catalog]
  received=[];stub=SimpleNamespace(tokenizer=tokenizer,context_limit=16384,complete=lambda m,**k:received.append(m))
  wrapper=ReverseBackend(stub,bank,item,source_id=row['id'],token_budget=2048);before=copy.deepcopy(messages)
  wrapper.complete(messages,256,time.monotonic()+60,tools)
  turn=wrapper.turns[0];ids=recorded[key]['original_ids'];expected=inject(messages,[examples[i] for i in ids[::-1]])
  checks={'selection_matches':turn['source_ids']==ids,'render_matches':received==[expected] and turn['rendered_source_ids']==ids[::-1],'token_count_equal':turn['prompt_tokens']==turn['rendered_prompt_tokens'],'input_unchanged':messages==before,'single_backend_call':len(received)==1}
  assert all(checks.values()),key
  counts['queries']+=1
  for k,v in checks.items():counts[k]+=int(v)
  details.append({'id':row['id'],'mode':mode,'source_ids':ids,'rendered_source_ids':turn['rendered_source_ids'],'prompt_tokens':turn['prompt_tokens']})
 if index%25==0:print(index,flush=True)
assert counts['queries']==299
report={'plan':str(plan_path),'plan_sha256':hashlib.sha256(plan_path.read_bytes()).hexdigest(),'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'source_sha256':hashlib.sha256(Path('scripts/p11_reverse_fewshot.py').read_bytes()).hexdigest(),'counts':counts,'cpu_pass':all(v==299 for v in counts.values()),'model_loaded':False,'ToolEnv_created':False,'details':details,'decision':'ready-for-optional-screen-after-P2-P3-P4-MMR','limitation':'Tokenizer-only integration establishes prompt isolation, not agent quality. No inference executed; cached ASR is older platform.'}
atomic_json(out,report);print(json.dumps({k:v for k,v in report.items() if k!='details'}))
