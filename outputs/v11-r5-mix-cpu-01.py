"""Freeze the already verified main/R4/R3 recipe; no model or sampler tuning."""
import collections,json
from pathlib import Path
from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json,timestamp
from r11_rationalize import digest
from render_fewshot_training import verify_paths

sources={
 'main':Path('outputs/v11-r5-render-main-e5-01'),
 'R4':Path('outputs/v11-r5-render-r4-grounded-e5-02'),
 'R3':Path('outputs/v11-r5-render-r3-reviewed-e5-01'),
}
out=Path('outputs/v11-r5-mixed-e5-cpu-01')
assert not out.exists()
paths=[Path(p) for p in ['outputs/splits.json','outputs/p4-training-partition-01/manifest.json','outputs/v8-r-agent-heldout-150-01/manifest.json']]
original,prepared,heldout=[json.loads(p.read_text()) for p in paths]
allowed=set(prepared['partitions']['train'])-set(heldout['ids'])
excluded=set(prepared['partitions']['train-heldout'])|set(heldout['ids'])
assert not allowed&excluded and allowed<=set(original['partitions']['train'])
assert digest('data/train/train.jsonl')==original['dataset_sha256']
rows=[];hashes={str(p):digest(p) for p in paths};arms={};groups=collections.defaultdict(list);prompts=collections.defaultdict(list);reference=None
for arm,folder in sources.items():
 reportpath=folder/'report.json';report=json.loads(reportpath.read_text());datapath=folder/'train-ready.jsonl'
 verify_paths(report['files_sha256'])
 identity={k:report[k] for k in ['retrieval','bank','max_seq_length','training_empty_source_fraction']}
 if reference is None:reference=identity
 assert identity==reference and identity['retrieval']=='e5' and identity['max_seq_length']==8072
 current=read_jsonl(datapath)
 assert len(current)==report['pairs'] and {r['source_id'] for r in current}==set(report['source_ids'])
 assert set(report['source_ids'])<=allowed
 for r in current:
  assert r['source_id'] not in r['demonstration_sources'] and not set(r['demonstration_sources'])&excluded
  assert r['total_tokens']==r['prompt_tokens']+r['completion_tokens']<=8072
  groups[r['trajectory_id']].append(r)
  prompts[r['prompt']].append(r)
 rows.extend(current);hashes.update({str(p):digest(p) for p in (reportpath,datapath)})
 arms[arm]={k:report[k] for k in ['trajectories','pairs','no_call_trajectories']}
assert len({r['id'] for r in rows})==len(rows)
for tid,pairs in groups.items():
 ordered=sorted(pairs,key=lambda r:r['step'])
 assert [r['step'] for r in ordered]==list(range(len(ordered)))
 assert [r['terminal'] for r in ordered]==[False]*(len(ordered)-1)+[True]
terminal_conflicts=[g for g in prompts.values() if len({r['terminal'] for r in g})>1]
assert not terminal_conflicts
alternatives=[{'ids':[r['id'] for r in group],'trajectory_ids':sorted({r['trajectory_id'] for r in group}),'target_count':len({r['completion'] for r in group})} for group in prompts.values() if len({r['completion'] for r in group})>1]
empty=sum(len(group)==1 for group in groups.values())
fraction=reference['training_empty_source_fraction']
assert abs(empty/len(groups)-fraction)<=1/len(groups)
out.mkdir(parents=True)
data=out/'train-ready.jsonl'
with data.open('x') as handle:
 for row in rows:handle.write(json.dumps(row,ensure_ascii=False)+'\n')
report={'time':timestamp(),'status':'CPU-prepared-not-training','arms':arms,'pairs':len(rows),'trajectories':len(groups),'no_call_trajectories':empty,'empty_fraction':empty/len(groups),'source_count':len({r['source_id'] for r in rows}),'max_total_tokens':max(r['total_tokens'] for r in rows),'exact_prompt_groups':len(prompts),'extra_exact_prompt_target_repetitions':sum(len(g)-len({r['completion'] for r in g}) for g in prompts.values()),'nonterminal_target_alternatives':alternatives,'terminal_continuation_conflicts':0,'recipe':reference,'sampler':'Concatenate all selected complete main/R4/R3 trajectories once; preserve previously chosen weights/duplicates; fixed-update seed and budget only after measured R7; no loss/heldout tuning.','input_sha256':{**hashes,'outputs/v11-r5-mix-cpu-01.py':digest('outputs/v11-r5-mix-cpu-01.py')},'files_sha256':{str(data):digest(data)},'limits':'Train-only; heldout disjoint; complete untruncated prompts; R3 semantic curation independent of frozen proxy gate; no model loaded or trained.'}
atomic_json(out/'report.json',report)
print(json.dumps({k:report[k] for k in ['pairs','trajectories','no_call_trajectories','max_total_tokens','terminal_continuation_conflicts']}))
