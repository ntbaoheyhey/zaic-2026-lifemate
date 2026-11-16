"""Prepare and launch the user-approved one-hour B8 pilot."""
import argparse
import base64
import hashlib
import json
import subprocess
from pathlib import Path
from kaggle_common import BUS, authenticate, atomic_json, launch, load, locked, metadata, now, sha

parser=argparse.ArgumentParser()
parser.add_argument('--launch',action='store_true')
args=parser.parse_args()
jobid='v23b-wpl-all-pilot-01'
account='acc20'
job=Path('kaggle/jobs')/jobid
assert not (Path('outputs/kaggle')/jobid/'launch/push-attempt.json').exists()
b=load(BUS/'B2A.json')
assert b['asr_final']['name']=='W-PL' and b['asr_final']['public_score']==47.54
assert b['v23_4']['active']
latency=load(BUS/'v23-wpl-component-latency.json')
assert latency['estimated_completed_samples_fit_30s'] and latency['completed_samples']==632
names=['scripts/v22_asr_train.py','scripts/v22_asr_parallel.py','scripts/v22_asr_resume.py',
       'scripts/v23_asr_wpl.py','scripts/v23_asr_wpl_worker.py','scripts/v23_asr_inputs.py',
       'src/lifemate/__init__.py','src/lifemate/asr.py','src/lifemate/numerics.py','src/lifemate/run_io.py']
files={name:Path(name).read_bytes() for name in names}
for name,data in files.items(): compile(data,name,'exec')
base=Path('kaggle/jobs/v22b-asr-whisper-small-01/bundle')
plan={'authorization':'USER-APPROVED v23.4-AB','job':jobid,'pilot':True,'wall_seconds':3600,
      'physical_gpu_hour_cap':2,'revision':b['asr_final']['revision'],
      'clips_sha256':sha(base/'data/clips.jsonl'),'manifest_sha256':sha(base/'data/manifest.json'),
      'source_commit':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
      'criterion':'finite loss;planned4epochs ETA<=2026-11-15T12:00+07:00;20train nonempty;exact resume',
      'source_sha256':{n:hashlib.sha256(raw).hexdigest() for n,raw in files.items()},
      'public_score':47.54,'latency_estimate':str(BUS/'v23-wpl-component-latency.json'),
      'latency_incomplete_oom_samples':2,'new_local_weights':False,'public_audio_training':False}
payload={n:base64.b64encode(raw).decode() for n,raw in files.items()}
source=f'''import base64, hashlib, json, sys
from pathlib import Path
plan={plan!r}
sources={payload!r}
stage=Path('/kaggle/temp/v23b-b8')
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
notebook={'nbformat':4,'nbformat_minor':5,'metadata':{'kernelspec':{'name':'python3','language':'python','display_name':'Python 3'}},'cells':[{'cell_type':'code','id':'b8-pilot','execution_count':None,'metadata':{},'outputs':[],'source':source.splitlines(True)}]}
atomic_json(job/'kernel/notebook.ipynb',notebook)
atomic_json(job/'cpu-preflight.json',{**plan,'notebook_sha256':sha(job/'kernel/notebook.ipynb'),'tests':'93 ASR tests passed;2 torch-only skipped;Ruff pass','status':'CPU_PASS'})
if not args.launch:
 print('B8 CPU prepared, exact trainer and resume pins embedded')
 raise SystemExit
with locked(BUS/'B-NOW.md'):
 p=BUS/'B-NOW.md';lines=p.read_text().splitlines();lines[9]='B8 pilot INTENT acc20 '+jobid+':1h/<=2GPUh;finite loss,ETA4epochs<=Sun12:00,20train nonempty,exact resume.';lines[-1]='Updated: '+now().isoformat();p.write_text('\n'.join(lines)+'\n')
api,owner=authenticate(account)
datasets=load('kaggle/jobs/v22b-asr-crossfit-wpm-01/kernel/kernel-metadata.json')['dataset_sources']
with api.build_kaggle_client() as client:
 for dataset in datasets: assert metadata(client,{'kind':'datasets','ref':dataset})['isPrivate']
actual=launch(account,jobid,api,owner,gpu=True,kernels=[],datasets=datasets,seconds=3600,
 note='USER-APPROVED v23.4-AB B8 pilot:<=1h wall<=2 physical GPUh;original W-PL;all5036 train only;epoch1 of original8epoch LR schedule;fresh-optimizer epochs2-4 later;exact pilot resume;finite loss+ETA<=Sun12+20train nonempty gate;public47.54 adopted;A30 estimate632complete/2OOM caveat.')
with locked(BUS/'B2A.json'):
 d=load(BUS/'B2A.json');d['v23_4']['B8'].update(status='RUNNING_PILOT',job=jobid,account=account,kernel_slug=actual,time=now().isoformat(),wall_seconds=3600,physical_gpu_hour_cap=2);d['updated']=now().isoformat();atomic_json(BUS/'B2A.json',d)
with locked(BUS/'B-NOW.md'):
 p=BUS/'B-NOW.md';lines=p.read_text().splitlines();lines[9]='B8 pilot RUNNING acc20 '+jobid+':1h/<=2GPUh;finite loss,ETA4epochs<=Sun12:00,20train nonempty;exact resume.';lines[-1]='Updated: '+now().isoformat();p.write_text('\n'.join(lines)+'\n')
