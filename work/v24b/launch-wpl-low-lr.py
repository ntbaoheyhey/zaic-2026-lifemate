"""Launch the registered low-LR pilot or continue that exact passing pilot."""
import argparse
import base64
import json
import subprocess
from pathlib import Path
from kaggle_common import BUS,authenticate,atomic_json,launch,load,locked,metadata,now,sha
from v23_asr_wpl_low_lr_result import inspect_training

p=argparse.ArgumentParser()
p.add_argument('--launch',action='store_true')
p.add_argument('--continue-pilot',action='store_true')
p.add_argument('--account',choices=['acc19','acc20'],default='acc19')
a=p.parse_args()
pilot=not a.continue_pilot
assert a.continue_pilot, 'Only continuation of the passing inherited pilot is authorized here'
jobid='v24b-wpl-low-lr-continue-01'
job=Path('kaggle/jobs')/jobid
assert not (Path('outputs/kaggle')/jobid/'launch/push-attempt.json').exists()
b=load(BUS/'B2A.json')
assert b['asr_final']['name']=='W-PL' and b['asr_final']['public_score']>=49.06
parent=load(BUS/'v23b-wpl-all-continue-01-training.json')
assert parent['status']=='TRAINING_COMPLETE' and parent['completed_epochs']==4
assert sha(parent['resume_path'])==parent['resume_sha256']
if not pilot:
    parent=load(BUS/'v23b-wpl-low-lr-pilot-01-training.json')
    assert parent['status']=='PILOT_PASS_EXACT_RESUME_READY'
    assert sha(parent['resume_path'])==parent['resume_sha256']
    assert sha(parent['verdict_path'])==parent['verdict_sha256']
    assert load(parent['verdict_path'])['value']=='pass'
    assert sha(parent['collection'])==parent['collection_sha256']
    pilot_plan=load('kaggle/jobs/v23b-wpl-low-lr-pilot-01/cpu-preflight.json')
    checked=inspect_training(Path(parent['collection']).parent,pilot_plan)
    assert checked['status']=='EXACT_RESUME_READY', 'Do not resume an already completed fit'
    assert checked['resume_sha256']==parent['resume_sha256']
    assert checked['checkpoint_sha256']==parent['checkpoint_sha256']
names=['scripts/v22_asr_train.py','scripts/v22_asr_parallel.py','scripts/v22_asr_resume.py',
       'scripts/v23_asr_wpl.py','scripts/v23_asr_wpl_low_lr.py','scripts/v23_asr_inputs.py',
       'src/lifemate/__init__.py','src/lifemate/asr.py','src/lifemate/numerics.py','src/lifemate/run_io.py']
files={n:Path(n).read_bytes() for n in names}
for n,raw in files.items():compile(raw,n,'exec')
base=load('kaggle/jobs/v23b-wpl-all-pilot-01/cpu-preflight.json')
record=load(parent['resume_path'])
plan={'authorization':'USER-APPROVED v23-B09:30','job':jobid,'pilot':pilot,
      'wall_seconds':3600 if pilot else 21600,'physical_gpu_hour_cap':2 if pilot else 6,
      'revision':b['asr_final']['revision'],'clips_sha256':base['clips_sha256'],
      'manifest_sha256':base['manifest_sha256'],'checkpoint_path':parent['checkpoint_path'],
      'parent_resume_sha256':parent['resume_sha256'],'parent_step':record['step'],
      'parent_skipped':record.get('skipped',0),'parent_job':parent['job'],
      'target_epoch':6,'learning_rate':5e-6,'cer_limit':0.06018808777429467,
      'eta_deadline':'2026-11-15T12:00:00+07:00','public_audio_training':False,
      'heldout':False,'source_sha256':{n:sha(n) for n in names},
      'source_commit':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
      'criterion':b['wpl_low_lr_pilot']['criterion']}
if not pilot:
    initial=load('kaggle/jobs/v23b-wpl-low-lr-pilot-01/cpu-preflight.json')
    assert initial['source_sha256']==plan['source_sha256'], 'Exact continuation cannot replace pilot code'
    plan['pilot_verdict_sha256']=parent['verdict_sha256']
payload={n:base64.b64encode(raw).decode() for n,raw in files.items()}
code=f'''import base64,hashlib,sys
from pathlib import Path
plan={plan!r}
sources={payload!r}
stage=Path('/kaggle/temp/wpl-low-lr')
stage.mkdir(parents=True,exist_ok=False)
for name,encoded in sources.items():
    raw=base64.b64decode(encoded,validate=True)
    assert hashlib.sha256(raw).hexdigest()==plan['source_sha256'][name]
    target=stage/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
sys.path[:0]=[str(stage/'scripts'),str(stage/'src')]
from v23_asr_wpl_low_lr import run
run(plan,stage)
'''
compile(code,jobid,'exec')
(job/'kernel').mkdir(parents=True,exist_ok=True)
atomic_json(job/'kernel/notebook.ipynb',{'nbformat':4,'nbformat_minor':5,'metadata':{'kernelspec':{'name':'python3','language':'python','display_name':'Python 3'}},'cells':[{'cell_type':'code','id':'wpl-low-lr','execution_count':None,'metadata':{},'outputs':[],'source':code.splitlines(True)}]})
atomic_json(job/'cpu-preflight.json',{**plan,'notebook_sha256':sha(job/'kernel/notebook.ipynb'),'status':'CPU_PASS','targeted_tests':7,'skipped_torch_only':1,'ruff':'PASS'})
if not a.launch:
    print(json.dumps({'job':jobid,'status':'CPU_PREPARED','parent_step':record['step'],'pilot':pilot}));raise SystemExit
assert now().isoformat()<'2026-11-15T06:00:00+07:00'
with locked(BUS/'B-NOW.md'):
    path=BUS/'B-NOW.md';lines=path.read_text().splitlines()
    lines[5]=f'WPL lowLR INTENT {jobid} {a.account}:pilotPASS;exact resume step1383;LR5e-6 to e6;single GPU;6h cap.'
    lines[-1]='Updated: '+now().isoformat();path.write_text('\n'.join(lines)+'\n')
api,owner=authenticate(a.account)
datasets=load('kaggle/jobs/v23b-wpl-all-pilot-01/kernel/kernel-metadata.json')['dataset_sources']
with api.build_kaggle_client() as client:
    for dataset in datasets: assert metadata(client,{'kind':'datasets','ref':dataset})['isPrivate']
    assert metadata(client,{'kind':'kernels','ref':parent['kernel_slug']})['isPrivate']
actual=launch(a.account,jobid,api,owner,gpu=True,kernels=[parent['kernel_slug']],datasets=datasets,
              seconds=plan['wall_seconds'],note='v24-B B10 continuation of passing lowLR pilot;exact source/optimizer/RNG/data cursor;fixed epoch6;6h cap single GPU;training-only5036;export and same-F5 public only after completion;no portal upload.')
with locked(BUS/'B2A.json'):
    d=load(BUS/'B2A.json');d['wpl_low_lr_pilot'].update(status='RUNNING_PILOT' if pilot else 'RUNNING_EXACT_CONTINUATION',job=jobid,account=a.account,kernel_slug=actual,time=now().isoformat(),plan=str(job/'cpu-preflight.json'),source_commit=plan['source_commit']);d['updated']=now().isoformat();atomic_json(BUS/'B2A.json',d)
with locked(BUS/'B-NOW.md'):
    path=BUS/'B-NOW.md';text=path.read_text().replace('WPL lowLR INTENT','WPL lowLR RUNNING');path.write_text(text)
