import collections,json,re
from datetime import datetime,date
from pathlib import Path
from autopilot_state import atomic_write,now
from cuda_latency import digest
from lifemate.data import read_jsonl,tools_from_catalog
from lifemate.native_agent import parse_native_plan
base=Path('outputs/v11-p');plan=Path('research/lifemate/v11-p-research42-plan.json')
original_path=Path('outputs/splits.json');prepared_path=Path('outputs/p4-training-partition-01/manifest.json');heldout_path=Path('outputs/v8-r-agent-heldout-150-01/manifest.json')
original,prepared,heldout=[json.loads(p.read_text()) for p in (original_path,prepared_path,heldout_path)]
allowed=set(prepared['partitions']['train'])-set(heldout['ids'])
excluded=set(prepared['partitions']['train-heldout'])|set(heldout['ids'])|set(original['partitions']['dev'])|set(original['partitions']['validation'])
assert not allowed&excluded and allowed<=set(original['partitions']['train'])
root=Path('../../../Downloads/train+public_test');raw=root/'train/train.jsonl'
assert digest(raw)==original['dataset_sha256']
rows={r['id']:r for r in read_jsonl(raw) if r['id'] in allowed};assert set(rows)==allowed
catalog=tools_from_catalog(root,'train')
mixpath=Path('outputs/v11-r5-mixed-e5-cpu-01/report.json');mix=json.loads(mixpath.read_text())
hashes={str(p):digest(p) for p in (plan,original_path,prepared_path,heldout_path,mixpath)}
for name,value in mix['input_sha256'].items():
 # R provenance includes repo-relative source names from its worktree.
 p=Path(name)
 if p.exists():assert digest(p)==value,(name,'changed')
for name,value in mix['files_sha256'].items():assert digest(name)==value
iso=re.compile(r'^\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})?)?$')
def temporal(calls):
 result=[]
 for call in calls:
  for key,value in call['arguments'].items():
   if isinstance(value,str) and iso.fullmatch(value):
    try:datetime.fromisoformat(value) if 'T' in value else date.fromisoformat(value)
    except ValueError:continue
    result.append((call['name'],key,value))
 return result
original_temporal={sid:temporal(r['label']['tool_calls']) for sid,r in rows.items()}
gold_ids={sid for sid,v in original_temporal.items() if v}
arms={'main':'outputs/v11-r5-render-main-e5-01','R4':'outputs/v11-r5-render-r4-grounded-e5-02','R3':'outputs/v11-r5-render-r3-reviewed-e5-01'}
summary={};detail={};all_sources=set();all_temporal=set();all_ids=set()
for arm,folder in arms.items():
 folder=Path(folder);reportpath=folder/'report.json';datapath=folder/'train-ready.jsonl';report=json.loads(reportpath.read_text())
 assert digest(reportpath)==mix['input_sha256'][str(reportpath)] and digest(datapath)==mix['input_sha256'][str(datapath)]
 hashes[str(reportpath)]=digest(reportpath);hashes[str(datapath)]=digest(datapath)
 sources=set();trajectories=set();tsources=set();ttrajectories=set();field_counts=collections.Counter();pairs=0;target_fields=0;target_pairs=0;by_source=collections.defaultdict(set)
 with datapath.open() as f:
  for line in f:
   r=json.loads(line);assert r['source_id'] in allowed and not set(r['demonstration_sources'])&excluded
   assert r['id'] not in all_ids;all_ids.add(r['id']);pairs+=1;sources.add(r['source_id']);trajectories.add(r['trajectory_id'])
   target=r['completion'].strip();assert target.endswith('<|im_end|>');target=target.removesuffix('<|im_end|>').rstrip()
   calls,_=parse_native_plan(target,catalog);assert all(c['name'] in catalog for c in calls)
   fields=temporal(calls)
   if fields:
    target_pairs+=1;target_fields+=len(fields);tsources.add(r['source_id']);ttrajectories.add(r['trajectory_id'])
    field_counts.update((name,key) for name,key,_ in fields)
    by_source[r['source_id']].update((name,key,value) for name,key,value in fields)
 assert pairs==report['pairs'] and len(trajectories)==report['trajectories']
 summary[arm]={'pairs':pairs,'trajectories':len(trajectories),'sources':len(sources),'temporal_pairs':target_pairs,'temporal_fields':target_fields,'temporal_trajectories':len(ttrajectories),'temporal_sources':len(tsources),'by_tool_argument':{name+'.'+key:n for (name,key),n in sorted(field_counts.items())}}
 detail[arm]={'sources':sorted(sources),'temporal_sources':sorted(tsources),'targets_by_source':{sid:[list(v) for v in sorted(values)] for sid,values in by_source.items()}}
 all_sources|=sources;all_temporal|=tsources
assert len(all_ids)==mix['pairs'] and len(all_sources)==mix['source_count']
# Fixed lexical indicators describe fit requests, not semantic correctness.
patterns={'weekday':r'\b(?:thứ\s+(?:hai|ba|tư|năm|sáu|bảy|[2-7])|chủ nhật)\b','relative_week':r'\btuần\s+(?:sau|tới|này)\b','duration_minutes':r'\bphút\b','relative_day':r'\b(?:ngày mai|ngày mốt|hôm nay|chiều nay|tối nay|sáng mai)\b'}
coverage={}
for name,pattern in patterns.items():
 ids={sid for sid in gold_ids if re.search(pattern,rows[sid]['audio_text'].lower())}
 coverage[name]={'fit_temporal_sources':len(ids),'in_mix_temporal_sources':len(ids&all_temporal)}
out=base/'research42-train-temporal-coverage-01.json';assert not out.exists() and not out.with_suffix('.details.json').exists()
result={'time':now(),'plan_sha256':digest(plan),'input_sha256':hashes,'fit_sources':len(allowed),'fit_temporal_sources':len(gold_ids),'mix_sources':len(all_sources),'mix_temporal_sources':len(all_temporal),'fit_temporal_sources_covered':len(gold_ids&all_temporal),'fit_temporal_sources_missing':len(gold_ids-all_temporal),'arms':summary,'lexical_lower_bound_coverage':coverage,'model_loaded':False,'training_changed':False,'limitations':['Counts measure presence of ISO-valued direct target arguments, not diversity or temporal reasoning quality.','Lexical indicators are overlapping lower bounds on original fit requests; no semantic label or inference score.','Gold/ASR trajectories and entity variants may repeat the same target. Counts are not independent examples.','All data remains local; no heldout/dev/validation target inspected in this audit.']}
for name,expected in hashes.items():assert digest(name)==expected
atomic_write(out,result);atomic_write(out.with_suffix('.details.json'),{'arms':detail,'fit_temporal_ids':sorted(gold_ids),'fit_temporal_missing':sorted(gold_ids-all_temporal)})
print(json.dumps({k:v for k,v in result.items() if k!='input_sha256'},ensure_ascii=False))
