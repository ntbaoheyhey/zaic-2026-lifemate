"""Collect only low-LR metrics, logs and resume metadata; never model tensors."""
import argparse,json
from pathlib import Path
from kaggle_common import BUS,authenticate,atomic_json,edit_claims,load,locked,now,sha,quota_usage
from v22_results import append_results
from v23_asr_wpl_low_lr import verdict
from v23_asr_wpl_low_lr_result import inspect_training

p=argparse.ArgumentParser();p.add_argument('--job',default='v23b-wpl-low-lr-pilot-01');a=p.parse_args()
job=a.job;record_path=BUS/(job+'-training.json')
if record_path.exists():print(json.dumps({'job':job,'status':load(record_path)['status'],'already_collected':True}));raise SystemExit
assert job in ['v24b-wpl-low-lr-continue-01']
claim=next(c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job']==job)
assert claim['session']=='V24B'
out=Path('outputs/kaggle')/job/'collected';saved=out/'collection.json'
if not saved.exists():
    api,_=authenticate(claim['account']);status=str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
    with edit_claims(handoff=str(BUS/'B-NOW.md')) as document:
        c=next(c for c in document['claims'] if c['job']==job);c.update(last_remote_status=status,last_verified_at=now().isoformat())
    if status not in ['COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED']:
        print(json.dumps({'job':job,'status':status}));raise SystemExit
    out.mkdir(parents=True,exist_ok=True)
    pattern=r'^(training|evaluation|install)[.]log$|^(pilot-verdict|result|provenance)[.]json$|^wpl-low-lr/[^/]+[.]jsonl?$|^wpl-low-lr/(latest|best)/resume[.]json$'
    cursor=None
    while True:
        files,cursor=api.kernels_output(claim['kernel_slug']+'/1',str(out),file_pattern=pattern,quiet=True,force=False,page_size=100,page_token=cursor)
        assert not any(Path(f).suffix in ['.pt','.bin','.safetensors'] for f in files)
        if not cursor:break
    q=api.quota_view().gpu_quota
    remaining=(q.total_time_allowed-q.time_used).total_seconds()/3600
    live_claim=next(c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job']==job)
    receipt={'job':job,'time':now().isoformat(),'remote_status':status,**quota_usage(live_claim,remaining),'quota_remaining':remaining,'weights_downloaded':False,'files_sha256':{str(f.relative_to(out)):sha(f) for f in out.rglob('*') if f.is_file()}}
    atomic_json(saved,receipt)
    with edit_claims(handoff=str(BUS/'B-NOW.md')) as document:
        c=next(c for c in document['claims'] if c['job']==job);c.update(status='done',collected_at=receipt['time'],gpu_hours_actual=receipt['gpu_hours_actual'],quota_remaining_after=remaining)
receipt=load(saved)
assert receipt['remote_status']=='COMPLETE','Retain error log and diagnose before retry'
plan=load(Path('kaggle/jobs')/job/'cpu-preflight.json')
verified=inspect_training(out,plan)
resume_path=out/'wpl-low-lr/latest/resume.json';resume=load(resume_path)
assert resume['identity']['wpl_all_stage']=='low_lr' and resume['identity']['epochs']==6
assert resume['identity']['learning_rate']==5e-6 and resume['identity']['train_clips']==5036
record={**verified,'job':job,'account':claim['account'],'kernel_slug':claim['kernel_slug'],'time':now().isoformat(),'collection':str(saved),'collection_sha256':sha(saved)}
if plan['pilot']:
    v=load(out/'pilot-verdict.json');assert v['resume_sha256']==sha(resume_path)
    progress=[]
    for line in (out/'training.log').read_text().splitlines():
        try:r=json.loads(line)
        except ValueError:continue
        if isinstance(r,dict) and 'loss' in r and 'step' in r:progress.append(r)
    local=verdict(progress,load(out/'wpl-low-lr/smoke.json'),load(out/'wpl-low-lr/seen-dev.json'),resume,plan,now())
    for k in ['value','finite_loss','new_updates','new_skipped_updates','train20_nonempty','seen_dev_pass']:assert local[k]==v[k],k
    record.update(status='PILOT_PASS_EXACT_RESUME_READY' if v['value']=='pass' else 'PILOT_FAILED_CLOSED',verdict_path=str(out/'pilot-verdict.json'),verdict_sha256=sha(out/'pilot-verdict.json'),verdict=v)
    append_results(BUS/'RESULTS.jsonl',[{'session':'B','time':record['time'],'model':'W-PL','checkpoint':'all-train-low-lr-step'+str(resume['step']),'recipe':'WPL all5036 e4 weights;fresh AdafactorLR5e-6;fixed e5-6 linear schedule;exact pilot state','epoch':resume['epoch'],'metric':'pilot_verdict','value':v['value'],'clips':5036,'job':job,'heldout':False,'seen_dev':v['seen_dev'],'new_updates':v['new_updates'],'new_skipped_updates':v['new_skipped_updates'],'gpu_hours_actual':receipt['gpu_hours_actual']}])
else:
    assert record['status'] in ['TRAINING_COMPLETE','EXACT_RESUME_READY']
atomic_json(record_path,record)
with locked(BUS/'B2A.json'):
    d=load(BUS/'B2A.json');d['wpl_low_lr_pilot'].update(status=record['status'],training_record=str(record_path),verdict=record.get('verdict'),time=record['time']);d['updated']=record['time'];atomic_json(BUS/'B2A.json',d)
print(json.dumps({'job':job,'status':record['status'],'step':record['step'],'verdict':record.get('verdict')}))
