import collections,json,math,random
from pathlib import Path
from lifemate.run_io import atomic_json,timestamp
from r11_rationalize import digest
from render_fewshot_training import verify_paths
root=Path('outputs/v11-r5-mixed-e5-cpu-01');report=json.loads((root/'report.json').read_text());verify_paths(report['files_sha256'])
rows=[json.loads(x) for x in (root/'train-ready.jsonl').read_text().splitlines()]
novelty=json.loads(Path('outputs/v11-r21-curated-novelty-cpu-01.json').read_text());verify_paths(novelty['input_sha256'])
novel={p['pair_id']:p['category'] for group in novelty['detail'].values() for p in group}
counts=collections.Counter(r['trajectory_id'] for r in rows)
order=list(range(len(rows)));random.Random(2026).shuffle(order)
def kind(row):
 return 'R3' if ':r3:' in row['id'] else 'R4' if ':main:' not in row['id'] else 'main'
def summary(indices):
 selected=[rows[i] for i in indices];ns=[r for r in selected if r['id'] in novel]
 return {'pairs':len(selected),'arms':dict(collections.Counter(kind(r) for r in selected)),'sources':len({r['source_id'] for r in selected}),'trajectory_ids':len({r['trajectory_id'] for r in selected}),'no_call_pairs':sum(counts[r['trajectory_id']]==1 for r in selected),'terminal_pairs':sum(r['terminal'] for r in selected),'r3_novelty':dict(collections.Counter(novel[r['id']] for r in ns)),'r3_pair_ids':[r['id'] for r in ns],'max_tokens':max(r['total_tokens'] for r in selected),'completion_tokens':sum(r['completion_tokens'] for r in selected)}
result={'time':timestamp(),'seed':2026,'sampler':'exact random.Random(seed).shuffle over full frozen dataset,as r11_pilot_trainer','all':summary(range(len(rows))),'prefixes':{str(n):summary(order[:n]) for n in [16,32,64,128]},'input_sha256':{str(p):digest(p) for p in [root/'train-ready.jsonl',root/'report.json',Path('outputs/v11-r21-curated-novelty-cpu-01.json'),Path('scripts/r11_pilot_trainer.py')]},'model_loaded':False,'scope':'Train-only sampler exposure audit;no seed or recipe changes,no training and no benefit/causal claim.'}
N=len(rows);K=sum(v!='exact_prior_pair' for v in novel.values());result['new_pair_population']=K
result['probability_zero_novel_r3_in128_uniform_without_replacement']=math.exp(sum(math.log((N-K-i)/(N-i)) for i in range(128)))
out=Path('outputs/v11-r24-sampler-exposure-cpu-01.json');assert not out.exists();atomic_json(out,result)
print(json.dumps({k:v for k,v in result.items() if k not in ['input_sha256']},ensure_ascii=False))
