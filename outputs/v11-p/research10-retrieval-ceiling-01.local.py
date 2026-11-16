import collections,hashlib,json,sys
from pathlib import Path
sys.path[:0]=['src','scripts']
from diagnose_v10 import selected
from l10_dynamic_fewshot import DynamicBank
from lifemate.data import make_input
from lifemate.run_io import atomic_json
plan_path=Path('research/lifemate/v11-p-research10-plan.json')
plan=json.loads(plan_path.read_text())
prior_path=Path('outputs/v11-p/research9-request-only-heldout-01.json')
prior=json.loads(prior_path.read_text())
asr_plan=json.loads(Path(prior['plan']).read_text())
asr_path=Path(asr_plan['data']['cached_asr'])
assert hashlib.sha256(asr_path.read_bytes()).hexdigest()==asr_plan['data']['cached_asr_sha256']
asr=json.loads(asr_path.read_text())
recorded={r['id']:r for r in prior['details'] if r['arm']=='BM25'}
rows=selected(Path('../../../Downloads/train+public_test'),'train-heldout')
bank=DynamicBank('outputs/e5-fewshot-bank-v4-02')
assert len(rows)==len(recorded)==150
assert not {r['id'] for r in rows}&{r['id'] for r in bank.examples}
by_id={r['id']:r for r in bank.examples}
all_names={n for r in bank.examples for n in r['tool_names']}
stats={m:collections.Counter() for m in ['gold','audio']}
missing_tools={m:collections.Counter() for m in stats}
details=[]
for row in rows:
 wanted={c['name'] for c in row['label']['tool_calls']}
 for mode in stats:
  if mode not in recorded[row['id']]:continue
  item=make_input(row,'train',asr if mode=='audio' else None)
  apps=set(item['context']['installed_apps'])
  allowed={n for app in item['context']['installed_apps'].values() for n in app['tools']}|{'sys.ask_missing_info'}
  eligible=[r for r in bank.examples if r['id']!=row['id'] and apps&set(r['apps']) and set(r['tool_names'])<=allowed]
  top=bank.candidates(item,allowed,row['id'])
  chosen=recorded[row['id']][mode]['ids']
  assert set(chosen)<={r['id'] for r in top}
  pools=[all_names,{n for r in eligible for n in r['tool_names']},{n for r in top for n in r['tool_names']},{n for rid in chosen for n in by_id[rid]['tool_names']}]
  categories={}
  for name in wanted:
   category=next((label for names,label in zip(pools,['absent_bank','ineligible','outside_top32','unselected']) if name not in names),'selected')
   categories[name]=category;stats[mode][category]+=1
   if category!='selected':missing_tools[mode][name]+=1
  st=stats[mode];st['samples']+=1;st['wanted_names']+=len(wanted)
  assert sum(category=='selected' for category in categories.values())==recorded[row['id']][mode]['covered']
  details.append({'id':row['id'],'mode':mode,'categories':categories,'eligible_count':len(eligible),'top_count':len(top),'selected_ids':chosen})
for mode,st in stats.items():
 assert sum(st[k] for k in ['absent_bank','ineligible','outside_top32','unselected','selected'])==st['wanted_names']
 st['missing_names']=st['wanted_names']-st['selected']
 st['ranking_or_selection_missing']=st['outside_top32']+st['unselected']
report={'plan':str(plan_path),'plan_sha256':hashlib.sha256(plan_path.read_bytes()).hexdigest(),'prior_report':str(prior_path),'prior_report_sha256':hashlib.sha256(prior_path.read_bytes()).hexdigest(),'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'stats':stats,'missing_tools':missing_tools,'details':details,'model_loaded':False,'ToolEnv_created':False,'limitation':'Label-aware demo coverage ceilings; union of32 or allbank cannot fit2048budget. No feasible agent gain, semantics, or latency claim; no model/parameter selection.'}
out=Path('outputs/v11-p/research10-retrieval-ceiling-01.json');assert not out.exists();atomic_json(out,report)
print(json.dumps({k:v for k,v in report.items() if k not in ['details','missing_tools']},ensure_ascii=False,indent=2))
