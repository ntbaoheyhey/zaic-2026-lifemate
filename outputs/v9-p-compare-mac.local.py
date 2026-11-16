import copy,hashlib,json,sys
from pathlib import Path
sys.path.insert(0,'scripts')
from autopilot_state import atomic_write
from diagnose_runs import paired_bootstrap,percentile
job,control,kind=sys.argv[1:4];assert kind in {'asr-context','repair'}
paths=[Path('outputs')/x for x in (control,job)]
runs=[json.loads(Path(str(p)+'.run.json').read_text()) for p in paths]
metrics=[json.loads(Path(str(p)+'.metrics.local.json').read_text()) for p in paths]
for r,m in zip(runs,metrics):
 assert r['status']=='complete' and m['samples']==152 and not m['missing_predictions']
 assert r['config']['backend']=='mlx' and r['config']['timeout']==60
assert runs[0]['models']==runs[1]['models']
assert runs[0]['selection_sha256']==runs[1]['selection_sha256']
configs=[{k:v for k,v in r['config'].items() if v is not None and k!='output'} for r in runs]
if kind=='asr-context':
 assert configs[0].get('asr_context_from_env',False) is False and configs[1]['asr_context_from_env'] is True
 for c in configs:c.pop('asr_context_from_env',None)
else:
 assert not configs[0].get('repair_env_arguments') and configs[1]['repair_env_arguments']=='research/lifemate/v8-r34-rules.json'
 assert configs[1]['argument_repair_rules_sha256']=='f8d173bb3d0c6bd2319110be8d8c3f8ab852cd784eb43c4f21dd718087fc8343'
 for c in configs:
  c.pop('repair_env_arguments',None);c.pop('argument_repair_rules_sha256',None)
assert configs[0]==configs[1],{k:(configs[0].get(k),configs[1].get(k)) for k in set(configs[0])|set(configs[1]) if configs[0].get(k)!=configs[1].get(k)}
arms=[]
for p,r,m in zip(paths,runs,metrics):
 arms.append(dict(id=p.name,score=m['score_with_recorded_timeouts'],timeouts=m['timeouts'],execution_errors=m['execution_errors'],zero_call=sum(d['predicted_calls']==0 for d in m['details']),empty_full_score=sum(d['gold_calls']==0 and d['score_with_recorded_timeouts']==1 for d in m['details']),p95_seconds=percentile([d['elapsed_seconds'] for d in m['details']],.95),run_sha256=hashlib.sha256(Path(str(p)+'.run.json').read_bytes()).hexdigest(),source_sha256=r['source_sha256']))
pair=paired_bootstrap(*metrics)
checks=dict(gain=pair['delta_points']>0,no_execution_errors=arms[1]['execution_errors']==0,empty_regression_at_most_two=arms[0]['empty_full_score']-arms[1]['empty_full_score']<=2,timeouts_increase_at_most_three=arms[1]['timeouts']<=arms[0]['timeouts']+3)
report=dict(id=job,control=control,kind=kind,platform='mac-mlx',samples=152,diagnostic_timeout=60,arms=arms,paired=pair,screen_checks=checks,eligible_for_kaggle_confirmation=all(checks.values()),best_updated=False,limitations=['Mac train proxy only; Kaggle confirmation required.']+(['Audio control had a missing lock at completion; no replacement owner was observed; do not use as deployment latency evidence.'] if 'audio' in control else []))
out=Path('research/lifemate')/(job+'-summary.json');assert not out.exists();atomic_write(out,report)
print(json.dumps({k:v for k,v in report.items() if k!='arms'},ensure_ascii=False))
