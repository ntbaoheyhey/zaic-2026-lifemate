"""Continue B8 only from a locally verified passing pilot and exact state."""
import argparse
import base64
import datetime
import hashlib
import json
import re
import subprocess
from pathlib import Path
from kaggle_common import BUS,authenticate,atomic_json,launch,load,locked,metadata,now,sha

p=argparse.ArgumentParser()
p.add_argument('--launch',action='store_true')
p.add_argument('--account',default='acc20',choices=['acc18','acc19','acc20'])
p.add_argument('--parent-job')
a=p.parse_args()
state=load(BUS/'v23.4-B8-pilot.json')
assert state['status']=='PILOT_PASS_READY_EXACT_CONTINUATION'
assert state['verdict']['value']=='pass' and state['verdict']['train_smoke_empty']==0
assert sha(state['verdict_path'])==state['verdict_sha256'] and sha(state['resume_path'])==state['resume_sha256']
pilot_state=dict(state)
if a.parent_job:
 assert re.fullmatch(r'v23b-wpl-all-continue-0[12]',a.parent_job)
 state=load(BUS/(a.parent_job+'-training.json'))
 assert state['status']=='EXACT_RESUME_READY' and state['source_pilot']==pilot_state['job']
 assert sha(state['resume_path'])==state['resume_sha256']
 assert sha(state['collection'])==state['collection_sha256']
 index=int(a.parent_job.rsplit('-',1)[-1])+1
else:
 index=1
jobid=f'v23b-wpl-all-continue-{index:02d}'
job=Path('kaggle/jobs')/jobid
assert not (Path('outputs/kaggle')/jobid/'launch/push-attempt.json').exists()
parent=load(state['resume_path'])
assert parent['identity']['wpl_all_stage'] in {'initial','continuation'}
assert parent['identity']['mode']=='final' and parent['identity']['train_clips']==5036
assert now()<datetime.datetime.fromisoformat('2026-11-15T06:00:00+07:00')
pilot_plan=load('kaggle/jobs/v23b-wpl-all-pilot-01/cpu-preflight.json')
names=list(pilot_plan['source_sha256'])
files={name:Path(name).read_bytes() for name in names}
# A continuation cannot silently replace its pilot's training, resume, or worker code.
for name,raw in files.items():
 assert hashlib.sha256(raw).hexdigest()==pilot_plan['source_sha256'][name],name
plan={k:v for k,v in pilot_plan.items() if k not in ['status','tests','notebook_sha256']}
plan.update(job=jobid,pilot=False,wall_seconds=21600,physical_gpu_hour_cap=12,
            parent_resume_sha256=state['resume_sha256'],
            source_pilot=pilot_state['job'],parent_job=state['job'],
            parent_step=parent['step'],parent_epoch=parent['epoch'],parent_cursor=parent['cursor'])
if a.parent_job:
 plan.update(previous_pilot_pass=True,original_pilot_verdict_sha256=pilot_state['verdict_sha256'])
else:
 plan['pilot_verdict_sha256']=pilot_state['verdict_sha256']
payload={n:base64.b64encode(raw).decode() for n,raw in files.items()}
source=f'''import base64,hashlib,json,sys
from pathlib import Path
plan={plan!r}
sources={payload!r}
stage=Path('/kaggle/temp/v23b-b8-long')
stage.mkdir(parents=True,exist_ok=False)
for name,encoded in sources.items():
    raw=base64.b64decode(encoded,validate=True)
    assert hashlib.sha256(raw).hexdigest()==plan['source_sha256'][name]
    target=stage/name
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_bytes(raw)
sys.path[:0]=[str(stage/'scripts'),str(stage/'src')]
from v23_asr_wpl_worker import run
run(plan,stage)
'''
compile(source,jobid,'exec')
(job/'kernel').mkdir(parents=True,exist_ok=True)
atomic_json(job/'kernel/notebook.ipynb',{'nbformat':4,'nbformat_minor':5,'metadata':{'kernelspec':{'name':'python3','language':'python','display_name':'Python 3'}},'cells':[{'cell_type':'code','id':'b8-exact-continuation','execution_count':None,'metadata':{},'outputs':[],'source':source.splitlines(True)}]})
atomic_json(job/'cpu-preflight.json',{**plan,'notebook_sha256':sha(job/'kernel/notebook.ipynb'),'status':'CPU_PASS_PILOT_VERIFIED','training_code_identical_to_pilot':True})
if not a.launch:
 print('B8 long continuation prepared;pilot pass and pinned state verified');raise SystemExit
with locked(BUS/'B-NOW.md'):
 p=BUS/'B-NOW.md';lines=p.read_text().splitlines();lines[9]=f'B8 long INTENT {jobid} {a.account}:pilot PASS;exact step{parent["step"]}/epoch{parent["epoch"]}/cursor{parent["cursor"]};same schedule/code.';lines[-1]='Updated: '+now().isoformat();p.write_text('\n'.join(lines)+'\n')
api,owner=authenticate(a.account)
datasets=load('kaggle/jobs/v23b-wpl-all-pilot-01/kernel/kernel-metadata.json')['dataset_sources']
with api.build_kaggle_client() as client:
 for dataset in datasets: assert metadata(client,{'kind':'datasets','ref':dataset})['isPrivate']
 assert metadata(client,{'kind':'kernels','ref':state['kernel_slug']})['isPrivate']
actual=launch(a.account,jobid,api,owner,gpu=True,kernels=[state['kernel_slug']],datasets=datasets,seconds=21600,
 note='USER-APPROVED v23.4 B8:passing1h pilot;exact optimizer/scheduler/scaler/RNG/cursor resume;originalWPL all5036;finishepoch1 using8epochschedule,thenwinningfreshoptimizerLR1e-5epochs2-4;oneGPU/process;no public training;6h platform wall;public beforeSun15.')
with locked(BUS/'B2A.json'):
 p=BUS/'B2A.json';d=load(p);d['v23_4']['B8'].update(status='LONG_RUNNING_FROM_PILOT',continuation_job=jobid,continuation_account=a.account,continuation_kernel_slug=actual,continuation_time=now().isoformat());d['asr_wpl_all_candidate']={'status':'TRAINING_FROM_PASSING_PILOT','job':jobid,'kernel_slug':actual,'account':a.account,'parent_pilot':pilot_state['job'],'parent_job':state['job'],'parent_resume_sha256':state['resume_sha256'],'planned_epochs':4,'train_clips':5036,'public_training_audio':False,'asr_final_changed':False};d['updated']=now().isoformat();atomic_json(p,d)
with locked(BUS/'B-NOW.md'):
 p=BUS/'B-NOW.md';lines=p.read_text().splitlines();lines[9]=f'B8 long RUNNING {jobid} {a.account}:pilot PASS;exact step{parent["step"]}/epoch{parent["epoch"]}/cursor{parent["cursor"]};same schedule/code.';lines[-1]='Updated: '+now().isoformat();p.write_text('\n'.join(lines)+'\n')
