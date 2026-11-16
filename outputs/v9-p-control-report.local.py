import hashlib,json,sys
from pathlib import Path
sys.path.insert(0,'scripts')
from autopilot_state import atomic_write
from diagnose_runs import percentile
out=Path('research/lifemate/v9-p-mac-controls-summary.json');assert not out.exists()
arms={}
for phase,job in [('gold','v9-p-best-mac-gold152-02'),('audio','v9-p-best-mac-audio152-01')]:
 base=Path('outputs')/job;run_path=Path(str(base)+'.run.json');run=json.loads(run_path.read_text());assert run['status']=='complete'
 assert run['config']['timeout']==60 and run['config']['backend']=='mlx'
 m=json.loads(Path(str(base)+'.metrics.local.json').read_text());assert m['samples']==152 and not m['missing_predictions']
 arms[phase]=dict(id=job,score=m['score_with_recorded_timeouts'],samples=m['samples'],timeouts=m['timeouts'],execution_errors=m['execution_errors'],zero_call=sum(d['predicted_calls']==0 for d in m['details']),empty_full_score=sum(d['gold_calls']==0 and d['score_with_recorded_timeouts']==1 for d in m['details']),p95_seconds=percentile([d['elapsed_seconds'] for d in m['details']],.95),run_sha256=hashlib.sha256(run_path.read_bytes()).hexdigest(),commit=run['commit'],selection_sha256=run['selection_sha256'],manifest_sha256=run['manifest_sha256'])
assert arms['gold']['selection_sha256']==arms['audio']['selection_sha256']
atomic_write(out,dict(id='v9-p-mac-controls',platform='mac-mlx',timeout=60,metric='Local train proxy; diagnostic Mac controls only; no Kaggle BEST promotion or A30 latency claim',arms=arms,best_updated=False))
print(json.dumps(arms,ensure_ascii=False))
