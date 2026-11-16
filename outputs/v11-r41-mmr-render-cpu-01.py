"""Rerender the fixed15-source feasibility witness; no final SFT dataset."""
import hashlib
import json
import os
import time
from pathlib import Path

from transformers import AutoTokenizer
from p11_mmr_quota import MMRQuotaBank
from completion_dataset import RawCompletionDataset
from r11_render_training import render
from render_fewshot_training import digest, verify_paths
from lifemate.data import read_jsonl, tools_from_catalog
from lifemate.run_io import atomic_json, timestamp

out=Path('outputs/v11-r41-mmr-render-cpu-01.json');assert not out.exists()
started=time.monotonic();limit=600
feasibility=Path('outputs/v11-r41-source-match-cpu-01.json');witness=json.loads(feasibility.read_text());verify_paths(witness['input_sha256'])
plan=json.loads(Path('outputs/v11-r6-agent-train16-plan-01.json').read_text());verify_paths(plan['runtime_hashes'])
paths=[feasibility,Path('outputs/v11-r6-agent-train16-plan-01.json'),Path('scripts/r11_render_training.py'),Path('scripts/render_fewshot_training.py'),Path('scripts/build_trajectories.py'),Path('scripts/completion_dataset.py'),Path('outputs/v11-r41-mmr-render-cpu-01.py')]
source_paths={'control':Path('outputs/v11-r5-main-trajectories-01'),'r3':Path('outputs/v11-r3-expanded-curated-01')}
trajectories={}
for arm,directory in source_paths.items():
    report=json.loads((directory/'report.json').read_text());verify_paths(report['files_sha256'])
    trajectories[arm]={r['id']:r for r in read_jsonl(directory/'trajectories.jsonl')}
    paths.extend([directory/'report.json',directory/'trajectories.jsonl'])
partition=json.loads(Path('outputs/p4-training-partition-01/manifest.json').read_text());heldout=set(json.loads(Path('outputs/v8-r-agent-heldout-150-01/manifest.json').read_text())['ids'])
allowed=set(partition['partitions']['train'])-heldout;excluded=set(partition['partitions']['train-heldout'])|heldout
bank=MMRQuotaBank('outputs/e5-fewshot-bank-v4-02');assert not excluded.intersection(r['id'] for r in bank.examples)
assert bank.pin['mmr_lambda']==0.7 and bank.pin['quota_max_empty']==1
assert bank.pin['policy_source_sha256']==plan['runtime_hashes']['outputs/v11-r6-agent-runtime-01/scripts/p11_mmr_quota.py']
model=Path('models/v10-d-main-4bit');tokenizer=AutoTokenizer.from_pretrained(model,local_files_only=True,trust_remote_code=False)
paths.extend(p for p in sorted(model.iterdir()) if p.is_file() and p.suffix in {'.json','.jinja','.txt'} and 'index' not in p.name)
catalog=tools_from_catalog(Path('data'),'train');details=[]
for index,match in enumerate(witness['strict_witness']):
    if time.monotonic()-started>limit:raise TimeoutError('CPU witness render budget exhausted')
    pairs={}
    for arm,key in [('control','control_trajectory'),('r3','r3_trajectory')]:
        trajectory=trajectories[arm][match[key]];assert trajectory['source_id']==match['source_id'] and trajectory['source_id'] in allowed
        pairs[arm]=render(trajectory,catalog,tokenizer,bank)
        assert len(pairs[arm])==match['pairs_each']
        assert sum(r['completion_tokens'] for r in pairs[arm])==match['target_tokens_each']
        assert all(not excluded.intersection(r['demonstration_sources']) and r['source_id'] not in r['demonstration_sources'] for r in pairs[arm])
        for row in pairs[arm]:
            if row['total_tokens']<=8072:RawCompletionDataset([row],tokenizer,allowed,8072).process(row)
    assert pairs['control'][0]['prompt']==pairs['r3'][0]['prompt']
    detail={**match,'arms':{arm:{'pairs':len(rows),'target_tokens':sum(r['completion_tokens'] for r in rows),'prompt_tokens':sum(r['prompt_tokens'] for r in rows),'max_total_tokens':max(r['total_tokens'] for r in rows),'whole_trajectory_fits':all(r['total_tokens']<=8072 for r in rows),'perstep_target_tokens':[r['completion_tokens'] for r in rows],'pair_sha256':[hashlib.sha256((r['prompt']+'\0'+r['completion']).encode()).hexdigest() for r in rows]} for arm,rows in pairs.items()},'changed_target_steps':[i for i,(a,b) in enumerate(zip(pairs['control'],pairs['r3'])) if a['completion']!=b['completion']],'same_initial_prompt':True}
    detail['both_fit']=all(arm['whole_trajectory_fits'] for arm in detail['arms'].values())
    details.append(detail)
    print(f'Rendered source {index+1}/{len(witness["strict_witness"])} both_fit={detail["both_fit"]}',flush=True)
kept=[d for d in details if d['both_fit']]
summary={'sources_tested':len(details),'both_fit_sources':len(kept),'excluded_sources':[d['source_id'] for d in details if not d['both_fit']],'pairs_per_arm':sum(d['pairs_each'] for d in kept),'target_tokens_per_arm':sum(d['target_tokens_each'] for d in kept),'changed_target_steps':sum(len(d['changed_target_steps']) for d in kept),'historical_novel_call_pairs':sum(len(d['novel_call_ids']) for d in kept),'prompt_tokens_per_arm':{arm:sum(d['arms'][arm]['prompt_tokens'] for d in kept) for arm in ['control','r3']}}
result={'time':timestamp(),'status':'cpu-MMR-witness-feasibility-complete','wall_seconds':time.monotonic()-started,'bank':bank.pin,'max_seq_length':8072,'summary':summary,'details':details,'source_sha256':plan['runtime_hashes'],'input_sha256':{str(p):digest(p) for p in paths},'scope':'Fixed15-source historicalE5 witness only, retainedMMR inference renderer/source exclusion, no model load or training. Entire trajectories excluded if either arm overcap. Not a final training dataset or model-gain test. Historical novelty is relative to fullE5 corpus, not a claim against an unrendered fullMMR corpus.','next_requirements':['Common main+groundedR4 exposure identical between arms.','Add identical no-call exposures using frozen train prevalence; do not train this action-only witness directly.','CompleteMMR render/cap audit of commonpool before any sampler; match supervised tokens/updates/seed and record different prompttoken compute.','Compare both trained arms against untouchedmain on fullheldout150 agent score, CIlo>0; no loss-based selection, no dev/public tuning.','No new training launched; explicit train full required for full training.']}
atomic_json(out,result);print(json.dumps({'status':result['status'],'summary':summary,'wall_seconds':result['wall_seconds']}))
