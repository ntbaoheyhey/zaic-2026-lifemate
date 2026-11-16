"""Inventory whole-trajectory matching; never emit a training dataset or train."""
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json, timestamp
from render_fewshot_training import digest, verify_paths

out = Path('outputs/v11-r41-source-match-cpu-01.json')
assert not out.exists()
dirs = [Path(p) for p in ['outputs/v11-r5-render-main-e5-01', 'outputs/v11-r5-render-r4-grounded-e5-02', 'outputs/v11-r3-expanded-render-e5-02']]
inputs = [Path('outputs/v11-r33-expanded-novelty-01.json'), Path('outputs/p4-training-partition-01/manifest.json'), Path('outputs/v8-r-agent-heldout-150-01/manifest.json'), Path('research/lifemate/r11-r31-coverage-proposal.md')]
reports, data = [], []
for directory in dirs:
    report = json.loads((directory / 'report.json').read_text())
    verify_paths(report['files_sha256'])
    reports.append(report)
    data.append(read_jsonl(directory / 'train-ready.jsonl'))
    inputs.extend([directory / 'report.json', directory / 'train-ready.jsonl'])
for key in ['retrieval', 'bank', 'max_seq_length', 'training_empty_source_fraction']:
    assert len({json.dumps(report[key], sort_keys=True) for report in reports}) == 1
partition = json.loads(inputs[1].read_text())
heldout = set(json.loads(inputs[2].read_text())['ids'])
allowed = set(partition['partitions']['train']) - heldout
excluded = set(partition['partitions']['train-heldout']) | heldout
novelty = json.loads(inputs[0].read_text())
verify_paths(novelty['input_sha256'])
novel_ids = {r['id'] for r in novelty['details'] if r['category'] != 'exact_prior_pair' and not r['terminal']}
assert len(novel_ids) == novelty['novel_call_pairs']
prior_pairs = {(r['prompt'], r['completion']) for rows in data[:2] for r in rows}
assert novel_ids == {r['id'] for r in data[2] if not r['terminal'] and (r['prompt'],r['completion']) not in prior_pairs}


def groups(rows, kind):
    grouped = defaultdict(list)
    for row in rows:
        assert row['source_id'] in allowed and row['source_id'] not in excluded
        assert row['source_id'] not in row['demonstration_sources']
        assert not excluded.intersection(row['demonstration_sources'])
        grouped[row['trajectory_id']].append(row)
    result = []
    for tid, pairs in sorted(grouped.items()):
        pairs.sort(key=lambda r:r['step'])
        assert [r['step'] for r in pairs] == list(range(len(pairs)))
        assert sum(r['terminal'] for r in pairs) == 1 and pairs[-1]['terminal']
        assert len({r['source_id'] for r in pairs}) == len({r['input_mode'] for r in pairs}) == 1
        result.append({'id':tid, 'kind':kind, 'source':pairs[0]['source_id'], 'mode':pairs[0]['input_mode'], 'pairs':len(pairs), 'tokens':sum(r['completion_tokens'] for r in pairs), 'token_vector':[r['completion_tokens'] for r in pairs], 'prompt_tokens':sum(r['prompt_tokens'] for r in pairs), 'initial_prompt_sha256':hashlib.sha256(pairs[0]['prompt'].encode()).hexdigest(), 'novel_call_ids':[r['id'] for r in pairs if r['id'] in novel_ids]})
    return result

main, augmented, expanded = [groups(rows, kind) for rows,kind in zip(data,['main','r4','r3'])]
novel = [r for r in expanded if r['novel_call_ids']]
base = main + augmented
by_source = defaultdict(list)
for row in base:
    by_source[row['source']].append(row)
criteria = {
    'same_source_mode': lambda a,b:a['mode']==b['mode'],
    'same_source_mode_paircount': lambda a,b:a['mode']==b['mode'] and a['pairs']==b['pairs'],
    'same_source_mode_paircount_targettokens':lambda a,b:a['mode']==b['mode'] and a['pairs']==b['pairs'] and a['tokens']==b['tokens'],
    'main_same_initial_prompt_paircount':lambda a,b:b['kind']=='main' and a['initial_prompt_sha256']==b['initial_prompt_sha256'] and a['pairs']==b['pairs'],
    'main_same_initial_prompt_paircount_targettokens':lambda a,b:b['kind']=='main' and a['initial_prompt_sha256']==b['initial_prompt_sha256'] and a['pairs']==b['pairs'] and a['tokens']==b['tokens'],
    'main_same_initial_prompt_perstep_targettokens':lambda a,b:b['kind']=='main' and a['initial_prompt_sha256']==b['initial_prompt_sha256'] and a['token_vector']==b['token_vector'],
}
matchings = {name:[{'r3':r,'controls':[b for b in by_source[r['source']] if predicate(r,b)]} for r in novel] for name,predicate in criteria.items()}
matchings = {name:[m for m in values if m['controls']] for name,values in matchings.items()}
summary = {name:{'r3_trajectories':len(ms),'sources':len({m['r3']['source'] for m in ms}),'novel_call_pairs':sum(len(m['r3']['novel_call_ids']) for m in ms)} for name,ms in matchings.items()}
# Select only a feasibility witness, one complete original-input trajectory per source.
strict = matchings['main_same_initial_prompt_paircount_targettokens']
rank = lambda ident:hashlib.sha256(('R41-fixed:'+ident).encode()).digest()
witness, seen = [], set()
for match in sorted(strict, key=lambda m:rank(m['r3']['id'])):
    r3 = match['r3']
    if r3['source'] in seen:
        continue
    control = min(match['controls'], key=lambda b:rank(b['id']))
    assert r3['source']==control['source'] and r3['mode']==control['mode'] and r3['pairs']==control['pairs'] and r3['tokens']==control['tokens']
    seen.add(r3['source'])
    witness.append({'source_id':r3['source'],'control_trajectory':control['id'],'r3_trajectory':r3['id'],'pairs_each':r3['pairs'],'target_tokens_each':r3['tokens'],'control_prompt_tokens':control['prompt_tokens'],'r3_prompt_tokens':r3['prompt_tokens'],'same_perstep_targettokens':r3['token_vector']==control['token_vector'],'novel_call_ids':r3['novel_call_ids']})
result = {'time':timestamp(),'status':'cpu-historical-e5-feasibility-only','novel_r3_trajectories':len(novel),'novel_r3_sources':len({r['source'] for r in novel}),'matching_coverage':summary,'strict_witness':witness,'witness_summary':{'sources':len(witness),'pairs_per_arm':sum(r['pairs_each'] for r in witness),'target_tokens_per_arm':sum(r['target_tokens_each'] for r in witness),'novel_call_pairs':sum(len(r['novel_call_ids']) for r in witness),'control_prompt_tokens':sum(r['control_prompt_tokens'] for r in witness),'r3_prompt_tokens':sum(r['r3_prompt_tokens'] for r in witness)},'checks':{'all_sources_train_only':True,'no_heldout_demonstration':True,'all_whole_trajectories':True,'r33_novelty_reproduced':True,'reports_sha256_verified':True},'input_sha256':{str(p):digest(p) for p in inputs},'script_sha256':digest('outputs/v11-r41-source-match-cpu-01.py'),'limitations':['Exact-text novelty is not semantic novelty or quality gain.','Matching only baseline rendering feasibility; no model or training dataset created.','Prompt token totals can differ after divergent action histories; matching supervised tokens alone does not match compute.','R4 variants change source entities; broad main+R4 matches are not an input-identical control. Strict witness uses original-input main only.','Retained MMR must be rerendered with source-family exclusion and fixed cap before final eligibility, matching, empty balance and sampler.','No new GPU run or full training authorized; full training requires exact user command.']}
atomic_json(out,result)
print(json.dumps({k:result[k] for k in ['status','novel_r3_trajectories','novel_r3_sources','matching_coverage','witness_summary','checks']}))
