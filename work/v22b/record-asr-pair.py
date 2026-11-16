"""Record a fully collected B3 pair once, then prepare its authorized follow-ups."""
import datetime
import fcntl
import hashlib
import json
import sys
from pathlib import Path

sys.path[:0] = ['.worktrees/ship/scripts', '.worktrees/ship/src']
from lifemate.run_io import atomic_json
from v22_asr_task_eval import score_pair
from v22_release_selected_asr import validate

bus = Path('outputs/handoff/v22')
job = sys.argv[1]
assert job.startswith('v22b-asr-pair-')
assert not (bus/'B3.done').exists(), 'B3 is already complete'
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
claim = next(c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job']==job)
assert claim['session']=='V22B' and claim['status']=='done'
folder = Path('outputs/kaggle')/job/'collected'
collection = load(folder/'collection.json')
assert collection['physical_cap_pass'] and not collection['model_weights_downloaded']
score_path = folder/'paired-score.json'
if not score_path.exists():
    score_pair(Path.home()/'Downloads/train+public_test', folder/'candidate.jsonl', folder/'control.jsonl', score_path)
result = load(score_path)
compact = {k:v for k,v in result.items() if k!='scores'}
selection = load(bus/'B2.done')['selected']
assert result['candidate']==selection['model'] and result['control']=='ASR2'
metadata = load(folder/'candidate.run.json')
provenance = load(folder/'pair-provenance.json')
assert metadata['status']=='complete' and metadata['samples']==152
assert provenance['spec_sha256']==metadata['spec_sha256']
export_dir = folder/'asr-eval'/result['candidate']
export = load(export_dir/'export.json')
assert sha(export_dir/'export.json')==provenance['inference_export_sha256']
assert export['parameters_conservative']==result['parameters_conservative']['asr']
assert export['epoch']==selection['epoch'] and export['cer']==selection['cer']
eligibility = load('work/v22b/'+selection['model']+'-eligibility.json')
assert export['revision']==eligibility['revision']
assert eligibility['release_date'][:10]<'2026-10-26'
for name, pin in export['files_sha256'].items():
    if not name.endswith('.safetensors'):
        assert sha(export_dir/name)==pin
now = datetime.datetime.now().astimezone().isoformat()
done = {
    'session':'B', 'time':now, 'status':'PROMOTED' if result['promote'] else 'KEEP_ASR2',
    'job':job, 'llm':'C2-c1178', 'llm_spec_sha256':metadata['spec_sha256'],
    'score_path':str(score_path), 'score_sha256':sha(score_path),
    'physical_gpu_hours':collection['physical_gpu_hours_actual'],
    'physical_gpu_hour_cap':3, **compact,
}
decision_path=bus/'B3.prepared.json'
atomic_json(decision_path,done)
handoff = load(bus/'B2A.json')
handoff['updated']=now
handoff['status']='B3_DONE_FOLLOWUPS_READY'
handoff['B3_result']=done
if result['promote']:
    record={**export, **{k:eligibility[k] for k in ('licence','release_date')},
        'status':'PROMOTED_FOR_EVAL','provisional':False,
        'params':export['parameters_conservative'], 'a152_gain':result['a152_gain'],
        'a152_at_50':result['a152_at_50']['value'],
        'mean_asr_seconds_per_sample':result['mean_asr_seconds_per_sample'],
        'kaggle_slug':claim['kernel_slug'], 'kernel_slug':claim['kernel_slug'],
        'source_type':'private_kernel_output','notebook_version':claim['notebook_version'],
        'model_subdirectory':'asr-eval/'+result['candidate'],
        'metadata_path':str(export_dir),
        'decision_sha256':sha(decision_path),
    }
    validate(record)
    handoff['asr_for_eval']=record
    atomic_json(bus/'asr-for-eval.json',record)
    recipe={'candidate':selection['model'],'epochs':selection['epoch'],
        'promoted':True,'revision':export['revision'],'screen_cer':selection['cer'],
        'decision_sha256':sha(decision_path),'batch_size':4,'eligibility':eligibility}
else:
    handoff['asr_for_eval'].update(provisional=False,decision_sha256=sha(decision_path))
    recipe={'candidate':'ASR2','epochs':2,'promoted':False,
        'revision':'5eb144179a02acc5e5ba31e748d22b0cf3e303b0',
        'screen_cer':0.129,'decision_sha256':sha(decision_path)}
atomic_json(bus/'asr-followup-recipe.json',recipe)
handoff['crossfit_transcripts'].update(status='READY_TO_LAUNCH',asr_name=recipe['candidate'],epochs=recipe['epochs'])
atomic_json(bus/'B2A.json',handoff)
results=bus/'RESULTS.jsonl'
with (bus/'RESULTS.jsonl.lock').open('a') as lock:
    fcntl.flock(lock,fcntl.LOCK_EX)
    existing=[json.loads(line) for line in results.read_text().splitlines()]
    for model,at50,at30,epoch in (
        (result['candidate'],result['a152_at_50'],result['a152_at_30'],selection['epoch']),
        ('ASR2',result['control_at_50'],result['control_at_30'],2),
    ):
        if any(r.get('job')==job and r.get('model')==model and r.get('metric')=='paired_A152_at_50' for r in existing):
            continue
        row={'session':'B','time':now,'model':model,'recipe':'Frozen C2-c1178; sample-batched ASR; paired50s watchdog',
            'epoch':epoch,'metric':'paired_A152_at_50','value':at50['value'],'clips':534,'samples':152,'job':job,
            'score_at_30':at30['value'],'details_at_50':at50,'details_at_30':at30,
            'candidate_promoted':result['promote'],'paired_gain':result['a152_gain']}
        with results.open('a') as handle: handle.write(json.dumps(row)+'\n')
lines=(bus/'B-NOW.md').read_text().splitlines()
lines[0]='Step: B2/B3/B6 DONE; B4 ready; B5 '+('ready' if result['promote'] else 'not applicable')+'.'
lines[1]='Running: no V22B GPU job; paired result collected, all tensors remain on Kaggle.'
lines[2]='Next: prepare/launch fixed-epoch crossfit on acc18'+(' and final fit on acc19.' if result['promote'] else '.')
lines[4]=f"ASR: {recipe['candidate']}; candidate A152@50={result['a152_at_50']['value']:.6f}; control={result['control_at_50']['value']:.6f}; gain={result['a152_gain']:.6f}."
lines[-1]='Updated: '+now
(bus/'B-NOW.md').write_text('\n'.join(lines)+'\n')
decision_path.replace(bus/'B3.done')
print(json.dumps({'B3':done['status'],**compact}),flush=True)
