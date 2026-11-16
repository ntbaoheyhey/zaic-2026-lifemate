"""Publish both completed source-isolated transcript folds exactly once."""
import datetime
import fcntl
import hashlib
import json
import sys
from pathlib import Path

sys.path[:0] = ['.worktrees/ship/scripts', '.worktrees/ship/src']
from lifemate.run_io import atomic_json
from v22_asr_crossfit import collect

load = lambda p: json.loads(Path(p).read_text())
def sha(p):
    with Path(p).open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()

bus = Path('outputs/handoff/v22')
if (bus/'B4.done').exists():
    print(json.dumps({'status':'ALREADY_DONE','receipt':'outputs/handoff/v22/B4.done'}))
    raise SystemExit(0)
job = sys.argv[1]
assert job.startswith('v22b-asr-crossfit-')
claim = next(c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job']==job)
assert claim['session']=='V22B' and claim['status']=='done' and claim['mode']=='crossfit'
folder = Path('outputs/kaggle')/job/'collected'
collection = load(folder/'collection.json')
assert collection['remote_status'] in {'COMPLETE','ERROR'} and collection['physical_cap_pass']
assert not collection['model_weights_downloaded']
recipe = load(bus/'asr-followup-recipe.json')
assert claim['recipe']==recipe and sha(bus/'B3.done')==recipe['decision_sha256']
followup = folder/'asr-followup'
recorded_recipe=load(followup/'recipe.json')
assert recorded_recipe['recipe']==recipe and recorded_recipe['mode']=='crossfit'
folds = [followup/f'fold{i}' for i in (0,1)]
for fold in folds:
    identity=load(fold/'identity.json')
    assert identity['candidate']==recipe['candidate'] and identity['epochs']==recipe['epochs']
    assert identity['revision']==recipe['revision']
output = bus/'asr-crossfit-transcripts.jsonl'
receipt_path=output.with_suffix('.receipt.json')
if receipt_path.exists():
    receipt=load(receipt_path)
    assert sha(output)==receipt['transcripts_sha256']
else:
    receipt=collect('.worktrees/ship/kaggle/jobs/v22b-asr-whisper-small-01/bundle/data',folds,output,recipe['screen_cer'])
assert receipt['clips']==5036 and receipt['sources']==1545 and receipt['source_disjoint']
assert receipt['asr_name']==recipe['candidate'] and receipt['epochs']==recipe['epochs']
now=datetime.datetime.now().astimezone().isoformat()
rows=[]
for i,fold in enumerate(folds):
    metrics=[json.loads(line) for line in (fold/'metrics.jsonl').read_text().splitlines()]
    final=next(m for m in metrics if m['epoch']==recipe['epochs'])
    rows.append({'session':'B','time':now,'model':recipe['candidate'],'recipe':'Fixed two source folds; pretrained initialization; unchanged ASR recipe','fold':i,'epoch':recipe['epochs'],'metric':'crossfit_fold_CER','value':final['cer'],'clips':final['clips'],'job':job})
rows.append({'session':'B','time':now,'model':recipe['candidate'],'recipe':'All train clips transcribed by the opposite source-fold model','epoch':recipe['epochs'],'metric':'crossfit_CER','value':receipt['cer'],'clips':5036,'sources':1545,'empty':receipt['empty'],'job':job,'transcripts_sha256':receipt['transcripts_sha256'],'physical_gpu_hours':collection['physical_gpu_hours_actual']})
with (bus/'RESULTS.jsonl.lock').open('a') as lock:
    fcntl.flock(lock,fcntl.LOCK_EX)
    existing=[json.loads(line) for line in (bus/'RESULTS.jsonl').read_text().splitlines()]
    with (bus/'RESULTS.jsonl').open('a') as handle:
        for row in rows:
            if not any(r.get('job')==job and r.get('metric')==row['metric'] and r.get('fold')==row.get('fold') for r in existing):
                handle.write(json.dumps(row)+'\n')
handoff=load(bus/'B2A.json')
handoff['updated']=now
handoff['status']='B4_DONE_CROSSFIT_READY'
handoff['crossfit_transcripts'].update(**receipt,time=now,path=str(output),job=job,physical_gpu_hours=collection['physical_gpu_hours_actual'])
atomic_json(bus/'B2A.json',handoff)
done={'session':'B','time':now,'job':job,**receipt,'path':str(output),'receipt_sha256':sha(receipt_path),'physical_gpu_hours':collection['physical_gpu_hours_actual'],'model_weights_downloaded':False}
p=bus/'B-NOW.md';lines=p.read_text().splitlines()
lines[0]='Step: B2/B3/B4/B5/B6 DONE; B7 early Solution1 packaging authorized by v22.2-A.'
active=[c['job'] for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c.get('session')=='V22B' and c.get('status') in {'running','claimed'}]
lines[1]='Running: '+(', '.join(active) if active else 'no V22B GPU job; both crossfit folds collected and verified.')
lines[2]='Next: continue frozen C1178 alpha1+ASR2 Solution1 packaging; do not repeat passed CUDA qualification or completed stages.'
lines[9]=f"Crossfit: READY5036 clips/1545 sources; {recipe['candidate']} epoch{recipe['epochs']}; CER={receipt['cer']:.6%}; delivered B2A."
lines[-1]='Updated: '+now;p.write_text('\n'.join(lines)+'\n')
atomic_json(bus/'B4.done',done)
print(json.dumps(done))
