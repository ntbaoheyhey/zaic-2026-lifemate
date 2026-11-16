import copy,json
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from transformers import AutoTokenizer
from paired_retrieval_audio import RetrievalSample
from cuda_release_entrypoint import verify_runtime
from l10_dynamic_fewshot import DynamicBank
from p11_fewshot_policy import PolicyBank
from p11_mmr_quota import MMRQuotaBank
from p11_reverse_fewshot import ReverseBank
from lifemate.data import load_runtime,read_jsonl,tools_from_catalog
from lifemate.fewshot import FewShotBank
from lifemate import fewshot
pkg=Path('/staged/package')
runtime=verify_runtime(json.loads((pkg/'configs/control-runtime.json').read_text()),structural=True)
meta=json.loads((pkg/'package.json').read_text());spec=meta['fewshot']
import hashlib
for name in ['tokenizer.json','tokenizer_config.json','chat_template.jinja']:
 assert hashlib.sha256((Path('/opt/lifemate/package')/meta['model_directory']/name).read_bytes()).hexdigest()==meta['merged_checkpoints']['model']['files_sha256'][name]
args=(pkg/spec['directory'],pkg/spec['original_manifest'])
assert meta['retrieval_arms']==['main-e5','main-mmr-quota']
banks={'main-e5':FewShotBank(*args),'main-mmr-quota':MMRQuotaBank(*args)}
rows=read_jsonl('/staged/dev-a-input/data/train/train.jsonl')[:2];assert len(rows)==2
sample=RetrievalSample.__new__(RetrievalSample)
sample.config=copy.deepcopy(meta['config']);sample.config['fewshot_bank']=banks['main-e5']
sample.root=Path('/staged/dev-a-input/data');sample.split='train';sample.catalog=tools_from_catalog(sample.root,'train')
original=load_runtime(sample.root,'train');counts=Counter();current_arm=None
def environment(split,sid,**kwargs):
 counts[(current_arm,sid)]+=1
 return original.ToolEnv(split,sid,**kwargs)
sample.runtime=SimpleNamespace(ToolEnv=environment)
class Backend:
 tokenizer=AutoTokenizer.from_pretrained(Path('/opt/lifemate/package')/meta['model_directory'],local_files_only=True)
 context_limit=16384
 def start_sample(self):self.turn=0
 def complete(self,*args,**kwargs):
  self.turn+=1
  if self.turn>1:return ''
  return '<tool_call>\n<function=sys.ask_missing_info>\n<parameter=tool_name>\n'+self.target+'\n</parameter>\n<parameter=params>\n'+json.dumps([self.param])+'\n</parameter>\n</function>\n</tool_call>'
sample.backend=Backend()
sample.asr=SimpleNamespace(transcribe=lambda *a,**k:'Tôi cần bổ sung thông tin.')
sample.tensor_count=sample.asr_count=0
sample.reset_memory_peak=lambda:None
sample.warmup_seconds=0;sample.banks=banks
results=[];original_backend=fewshot.FewShotBackend
for arm in banks:
 current_arm=arm
 for row in rows:
  assert not {'label','final_state','audio_text'}&row.keys()
  allowed=[n for app in row['context']['installed_apps'].values() for n in app['tools']]
  sample.backend.target=next(n for n in allowed if sample.catalog[n]['parameters'].get('required'))
  sample.backend.param=sample.catalog[sample.backend.target]['parameters']['required'][0]
  events=[];result=sample({**row,'_retrieval_arm':arm},lambda e:events.append(copy.deepcopy(e)))
  trace=result['trace'];pred=result['prediction']
  assert not trace['timed_out'] and not trace['execution_error'],trace
  assert counts[(arm,row['id'])]==1
  assert pred['tool_calls']==events[-1]['tool_calls'] and len(pred['tool_calls'])==1
  assert pred['tool_calls'][0]['name']=='sys.ask_missing_info'
  assert pred['state_hash']==events[-1]['state_hash']
  assert any(e.get('pending_tool_call') for e in events)
  assert trace['retrieval_arm']==arm and trace['retrieval_pin']==banks[arm].pin
  assert sample.config['fewshot_bank'] is banks['main-e5'] and fewshot.FewShotBackend is original_backend
  assert trace['fewshot']['turns'][0]['examples']>=2
  if arm=='main-bm25-reverse':
   for turn in trace['fewshot']['turns']:
    assert turn['rendered_source_ids']==turn['source_ids'][::-1]
    assert turn['rendered_prompt_tokens']==turn['prompt_tokens']
  results.append({'arm':arm,'id':row['id'],'actual_calls':len(pred['tool_calls']),'environments':counts[(arm,row['id'])],'journal_events':len(events),'demo_examples':trace['fewshot']['turns'][0]['examples'],'pass':True})
report={'status':'PASS','samples':2,'payload_meta_sha256':hashlib.sha256((pkg/'package.json').read_bytes()).hexdigest(),'arms':list(banks),'cases':results,'total_environments':sum(counts.values()),'total_actual_calls':sum(x['actual_calls'] for x in results),'runtime':runtime,'model_loaded':False,'quality_scored':False,'substitutions':['deterministic ASR text','deterministic LLM sys.ask_missing_info','CUDA model init and memory accounting bypassed'],'limitation':'CPU integration only; no quality/CUDA/latency claim. Real pinned controller, token selection, ToolEnv, and execution journal. Required preflight4 remains before push.'}
Path('/out/report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ['cases','runtime']}))
