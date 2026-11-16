"""Read-only train exposure audit; never change R's frozen sampling plan."""
import collections,json,random,re
from datetime import date,datetime
from pathlib import Path
from autopilot_state import atomic_write,now
from cuda_latency import digest
from lifemate.data import tools_from_catalog
from lifemate.native_agent import parse_native_plan
planpath=Path('research/lifemate/v11-p-research43-plan.json');plan=json.loads(planpath.read_text())
for name,sha in plan['input_sha256'].items():assert digest(name)==sha,(name,'changed')
root=Path('outputs/v11-r5-mixed-e5-cpu-01');mix=json.loads((root/'report.json').read_text());rows=[json.loads(line) for line in (root/'train-ready.jsonl').read_text().splitlines()]
assert len(rows)==mix['pairs']==5935 and digest(root/'train-ready.jsonl')==mix['files_sha256'][str(root/'train-ready.jsonl')]
pilot=json.loads(Path('outputs/kaggle/v11-r5-cuda-pilot-01/cuda-pilot.json').read_text());config=pilot['config'];assert config['updates']==8 and config['accumulation']==4 and config['seed']==2026 and config['checkpoint_steps']==[4,8]
allowed=set(pilot['allowed_sources']);excluded=set(pilot['excluded_sources']);assert not allowed&excluded
catalog=tools_from_catalog(Path('../../../Downloads/train+public_test'),'train')
iso=re.compile(r'^\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})?)?$')
parsed=[]
for r in rows:
 assert r['source_id'] in allowed and not ({r['source_id']}|set(r['demonstration_sources']))&excluded
 text=r['completion'].strip();assert text.endswith('<|im_end|>');calls,_=parse_native_plan(text.removesuffix('<|im_end|>').rstrip(),catalog)
 fields=[]
 for c in calls:
  for k,v in c['arguments'].items():
   if isinstance(v,str) and iso.fullmatch(v):
    try:datetime.fromisoformat(v) if 'T' in v else date.fromisoformat(v)
    except ValueError:continue
    fields.append(c['name']+'.'+k)
 parsed.append({'id':r['id'],'source_id':r['source_id'],'trajectory_id':r['trajectory_id'],'completion_tokens':r['completion_tokens'],'total_tokens':r['total_tokens'],'temporal_fields':fields,'tool_names':[c['name'] for c in calls],'terminal':r['terminal']})
def summary(indices):
 subset=[parsed[i] for i in indices];temporal=[r for r in subset if r['temporal_fields']];tokens=sum(r['completion_tokens'] for r in subset)
 return {'pairs':len(subset),'sources':len({r['source_id'] for r in subset}),'terminal_pairs':sum(r['terminal'] for r in subset),'completion_tokens':tokens,'temporal_pairs':len(temporal),'temporal_sources':len({r['source_id'] for r in temporal}),'temporal_fields':sum(len(r['temporal_fields']) for r in temporal),'completion_tokens_in_temporal_pairs':sum(r['completion_tokens'] for r in temporal),'completion_token_share_in_temporal_pairs':sum(r['completion_tokens'] for r in temporal)/tokens,'by_tool_argument':dict(sorted(collections.Counter(k for r in temporal for k in r['temporal_fields']).items()))}
order=list(range(len(rows)));random.Random(config['seed']).shuffle(order)
full=summary(range(len(rows)));previous=json.loads(Path('outputs/v11-p/research42-train-temporal-coverage-01.json').read_text());assert full['temporal_fields']==sum(a['temporal_fields'] for a in previous['arms'].values())
result={'time':now(),'plan_sha256':digest(planpath),'input_sha256':plan['input_sha256'],'config':config,'all':full,'checkpoint_prefixes':{str(step*config['accumulation']):summary(order[:step*config['accumulation']]) for step in config['checkpoint_steps']},'sampled_ids':[rows[i]['id'] for i in order[:32]],'model_loaded':False,'recipe_changed':False,'limitations':['Temporal-target presence is supervision exposure only; it does not establish learnability or quality gain.','Token share counts the entire completion of each temporal pair, not tokens inside temporal arguments.','First32 is the fixed production order, not selected by this audit. No source,seed,budget or checkpoint changes.','No evaluation labels were read; local training IDs stay outside committed report.']}
for name,sha in plan['input_sha256'].items():assert digest(name)==sha,(name,'changed during audit')
out=Path('outputs/v11-p/research43-pilot-temporal-exposure-01.json');assert not out.exists();atomic_write(out,result)
print(json.dumps({k:v for k,v in result.items() if k in ['all','checkpoint_prefixes']},ensure_ascii=False))
