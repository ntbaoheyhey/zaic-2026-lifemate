import collections,hashlib,json,sys,time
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
plan_path=Path('research/lifemate/v11-p-research7-plan.json')
plan=json.loads(plan_path.read_text())
out=Path('outputs/v11-p/research7-char4-heldout-01.json');assert not out.exists()
def char4(text):
 text=' '.join(terms(text))
 return [text[i:i+4] for i in range(max(0,len(text)-3))]
class Char4Bank(DynamicBank):
 def __init__(self,*args,**kwargs):
  super().__init__(*args,**kwargs)
  self.docs={r['id']:collections.Counter(char4(example_text(r))) for r in self.examples}
  self.df=collections.Counter(token for doc in self.docs.values() for token in doc)
  self.avglen=sum(sum(doc.values()) for doc in self.docs.values())/len(self.docs)
 def candidates(self,item,allowed_tools,source_id):
  apps=set(item['context']['installed_apps'])
  history=[x['text'] for x in item.get('history',[]) if x['role']=='user']
  query=collections.Counter(char4(' '.join([item['request']]*2+history[-2:])))
  candidates=[r for r in self.examples if r['id']!=source_id and apps&set(r['apps']) and set(r['tool_names'])<=allowed_tools]
  return sorted(candidates,key=lambda r:(-self.score(query,r),-len(apps&set(r['apps'])),len(set(r['apps'])-apps),r['reference_tokens'],r['id']))[:32]
root=Path('../../../Downloads/train+public_test');rows=selected(root,'train-heldout')
transcripts=json.loads(Path(plan['data']['cached_asr']).read_text())
catalog=tools_from_catalog(root,'train')
tokenizer=AutoTokenizer.from_pretrained('models/v10-d-main-4bit',local_files_only=True)
stub=SimpleNamespace(tokenizer=tokenizer,context_limit=16384,complete=lambda *a,**k:None)
arms={'BM25':DynamicBank('outputs/e5-fewshot-bank-v4-02'),'char4':Char4Bank('outputs/e5-fewshot-bank-v4-02')}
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
a,b=stats['BM25'],stats['char4']
gates={'gold_covered_names_no_decrease':b['gold']['covered_names']>=a['gold']['covered_names'],'paired_audio_covered_names_strict_increase':b['audio']['covered_names']>a['audio']['covered_names'],'paired_demo_set_change_no_increase':stability['char4']['set_changed']<=stability['BM25']['set_changed']}
report={'plan':str(plan_path),'plan_sha256':hashlib.sha256(plan_path.read_bytes()).hexdigest(),'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'partition':'train-heldout','source_baseline_choices_verified':verified,'model_loaded':False,'ToolEnv_created':False,'stats':stats,'stability':stability,'cpu_gates':gates,'decision':'queue-after-P2-P3-P4' if all(gates.values()) else 'reject-cpu','details':details,'limitation':plan['data']['source_limitation']+' CPU retrieval coverage is not agent score; no dev/public selection.'}
atomic_json(out,report);print(json.dumps({k:v for k,v in report.items() if k!='details'},ensure_ascii=False))
