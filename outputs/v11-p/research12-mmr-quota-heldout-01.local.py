import math,collections,hashlib,json,sys,time
from pathlib import Path
from types import SimpleNamespace
sys.path[:0]=['src','scripts']
from transformers import AutoTokenizer
from diagnose_v10 import selected
from l10_dynamic_fewshot import DynamicBank,example_text,terms
from lifemate.data import make_input,tools_from_catalog
from lifemate.fewshot import FewShotBackend
from lifemate.native_agent import build_messages
from lifemate.run_io import atomic_json
plan_path=Path('research/lifemate/v11-p-research12-plan.json')
plan=json.loads(plan_path.read_text())
out=Path('outputs/v11-p/research12-mmr-quota-heldout-01.json');assert not out.exists()
class MMRBank(DynamicBank):
 def __init__(self,*args,**kwargs):
  super().__init__(*args,**kwargs)
  self.norm={rid:math.sqrt(sum(v*v for v in doc.values())) for rid,doc in self.docs.items()}
 def candidates(self,item,allowed_tools,source_id):
  original=super().candidates(item,allowed_tools,source_id)
  if not original:return []
  history=[x['text'] for x in item.get('history',[]) if x['role']=='user']
  query=collections.Counter(terms(' '.join([item['request']]*2+history[-2:])))
  scores={r['id']:self.score(query,r) for r in original}
  maximum=max(scores.values()) or 1
  order={r['id']:i for i,r in enumerate(original)}
  ranked=[original[0]];remaining=list(original[1:])
  def cosine(a,b):
   da,db=self.docs[a['id']],self.docs[b['id']]
   return sum(v*db.get(t,0) for t,v in da.items())/max(self.norm[a['id']]*self.norm[b['id']],1e-15)
  while remaining:
   def key(r):
    value=.7*scores[r['id']]/maximum-.3*max(cosine(r,chosen) for chosen in ranked)
    return (-value,order[r['id']])
   chosen=min(remaining,key=key);ranked.append(chosen);remaining.remove(chosen)
  assert {r['id'] for r in original}=={r['id'] for r in ranked}
  filtered=[];empty_seen=False
  for row in ranked:
   if not row["actual_calls"]:
    if empty_seen:continue
    empty_seen=True
   filtered.append(row)
  return filtered
root=Path('../../../Downloads/train+public_test');rows=selected(root,'train-heldout')
assert hashlib.sha256(Path(plan['data']['cached_asr']).read_bytes()).hexdigest()==plan['data']['cached_asr_sha256']
transcripts=json.loads(Path(plan['data']['cached_asr']).read_text())
catalog=tools_from_catalog(root,'train')
tokenizer=AutoTokenizer.from_pretrained('models/v10-d-main-4bit',local_files_only=True)
stub=SimpleNamespace(tokenizer=tokenizer,context_limit=16384,complete=lambda *a,**k:None)
arms={'BM25':DynamicBank('outputs/e5-fewshot-bank-v4-02'),'mmr_quota':MMRBank('outputs/e5-fewshot-bank-v4-02')}
recorded={r['id']:r for r in json.loads(Path('outputs/v11-p/heldout-demo-audit-01.json').read_text())['details'] if r['arm']=='BM25'}
assert not {r['id'] for r in rows}&{r['id'] for r in arms['BM25'].examples}
stats={arm:{mode:collections.Counter() for mode in ['gold','audio']} for arm in arms}
stability={arm:collections.Counter() for arm in arms};details=[];verified=0
for index,row in enumerate(rows,1):
 items={'gold':make_input(row,'train')}
 if row['id'] in plan['data']['complete_asr_ids']:items['audio']=make_input(row,'train',transcripts)
 wanted={c['name'] for c in row['label']['tool_calls']}
 allowed={n for app in items['gold']['context']['installed_apps'].values() for n in app['tools']}|{'sys.ask_missing_info'}
 tools=[{'type':'function','function':{k:catalog[n][k] for k in ('name','description','parameters','returns') if k in catalog[n]}} for n in sorted(allowed) if n in catalog]
 for arm,bank in arms.items():
  choices={}
  for mode,item in items.items():
   backend=FewShotBackend(stub,bank,item,source_id=row['id'],token_budget=2048)
   backend.complete(build_messages(item),256,time.monotonic()+60,tools)
   ids=backend.turns[0]['source_ids'];demos=[r for r in bank.examples if r['id'] in ids]
   names={n for r in demos for n in r['tool_names']};empty=sum(not r['actual_calls'] for r in demos)
   choices[mode]={'ids':ids,'covered':len(wanted&names),'wanted':len(wanted),'empty':empty}
   st=stats[arm][mode];st['samples']+=1;st['covered_names']+=len(wanted&names);st['wanted_names']+=len(wanted)
   st['empty_demos']+=empty;st['no_demos']+=not demos
   if arm=='BM25' and mode=='gold':
    assert ids==recorded[row['id']]['selected_ids']
    assert backend.turns[0]['additional_tokens']==recorded[row['id']]['additional_tokens']
    verified+=1
  if 'audio' in choices:
   st=stability[arm];a,b=choices['gold'],choices['audio'];st['samples']+=1;st['set_changed']+=set(a['ids'])!=set(b['ids']);st['order_changed']+=a['ids']!=b['ids'];st['gold_covered']+=a['covered'];st['audio_covered']+=b['covered']
  details.append({'id':row['id'],'arm':arm,**choices})
 if index%25==0:print(index,flush=True)
a,b=stats['BM25'],stats['mmr_quota']
gates={'gold_coverage_at_least_frozen_MMR':b['gold']['covered_names']>=plan['cpu_gate']['gold_coverage_at_least_frozen_MMR'],'audio_coverage_at_least_frozen_MMR':b['audio']['covered_names']>=plan['cpu_gate']['audio_coverage_at_least_frozen_MMR'],'gold_empty_at_most_BM25':b['gold']['empty_demos']<=plan['cpu_gate']['gold_empty_at_most_BM25'],'audio_empty_at_most_BM25':b['audio']['empty_demos']<=plan['cpu_gate']['audio_empty_at_most_BM25']}

assert set(gates)==set(plan['cpu_gate'])
assert verified==150 and stats['BM25']['audio']['samples']==149

report={'plan':str(plan_path),'plan_sha256':hashlib.sha256(plan_path.read_bytes()).hexdigest(),'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'partition':'train-heldout','source_baseline_choices_verified':verified,'model_loaded':False,'ToolEnv_created':False,'stats':stats,'stability':stability,'cpu_gates':gates,'decision':'queue-after-P2-P3-P4' if all(gates.values()) else 'reject-cpu','details':details,'limitation':plan['data']['source_limitation']+' CPU retrieval coverage is not agent score; no dev/public selection.'}
atomic_json(out,report);print(json.dumps({k:v for k,v in report.items() if k!='details'},ensure_ascii=False))
