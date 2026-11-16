"""Freeze B's tested trainer with C's pinned train-only CPU transform."""
import base64
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from kaggle_common import BUS, atomic_json, load, locked, now, sha
from v23_asr_augmentation import SPEC_AUGMENT, validate_config

JOB = 'v23b-asr-wpm-augmentation-01'
request = next(r for r in load(BUS/'C2B.json')['dataset_proposals'] if r['id']=='C1b-train-augmentation-v1')
assert request['leak_check']=='pass' and request['public_or_dev_audio_used_for_training'] is False
assert request['seed']==231113 and request['specaugment']==SPEC_AUGMENT
names = ['scripts/v22_asr_train.py','scripts/v22_asr_parallel.py','scripts/v22_asr_resume.py',
         'scripts/v23_asr_augmentation.py','scripts/v23_asr_inputs.py',
         'src/lifemate/__init__.py','src/lifemate/asr.py','src/lifemate/numerics.py','src/lifemate/run_io.py']
files = {name:Path(name).read_bytes() for name in names}
for name in ['scripts/c_train_augmentation.py','scripts/c_audio_preproc.py']:
    files[name] = subprocess.check_output(['git','-C','../c-asr','show',request['commit']+':'+name])
assert hashlib.sha256(files[request['entrypoint']]).hexdigest()==request['entrypoint_sha256']
pins = {name:hashlib.sha256(raw).hexdigest() for name,raw in files.items()}
profile = {'id':request['id'],'leak_check':'pass','seed':231113,'training_scope':'ASR_TRAIN4502',
           'specaugment':SPEC_AUGMENT,'files_sha256':{Path(name).name:pins[name] for name in files if name.startswith('scripts/c_')}}
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    for name,raw in files.items():
        p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
    (root/'profile.json').write_text(json.dumps(profile))
    validate_config(profile,root/'scripts')
    code = "import numpy as np;from v23_asr_augmentation import load_profile;from pathlib import Path;import sys;root=Path(sys.argv[1]);p=load_profile(root/'profile.json',receipt_path=root/'receipt.jsonl');x=np.sin(np.arange(16000,dtype=np.float32)*0.1)*0.05;state=p.state_dict();a=p(x);p.load_state_dict(state);b=p(x);assert np.array_equal(a,b) and np.isfinite(a).all();print('Pinned C function, B profile, and exact RNG smoke PASS')"
    env=dict(os.environ,PYTHONPATH=os.pathsep.join([str(root/'scripts'),str(root/'src')]))
    subprocess.run([sys.executable,'-c',code,str(root)],env=env,check=True)
base=Path('kaggle/jobs/v22b-asr-whisper-small-01/bundle')
payload={'request':request['id'],'leak_check':'pass','C_commit':request['commit'],
         'B_commit':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
         'profile':profile,'source_sha256':pins,'sources':{n:base64.b64encode(raw).decode() for n,raw in files.items()},
         'clips_sha256':sha(base/'data/clips.jsonl'),'manifest_sha256':sha(base/'data/manifest.json'),
         'revision':load(base/'pins.json')['vinai/PhoWhisper-medium']['revision']}
source=Path('work/v23b/augmentation-worker.py').read_text().replace('PAYLOAD_LITERAL',repr(payload))
compile(source,JOB,'exec')
job=Path('kaggle/jobs')/JOB;kernel=job/'kernel';kernel.mkdir(parents=True,exist_ok=True)
assert not (Path('outputs/kaggle')/JOB/'launch/push-attempt.json').exists()
notebook={'nbformat':4,'nbformat_minor':5,'metadata':{'kernelspec':{'name':'python3','language':'python','display_name':'Python 3'}},'cells':[{'cell_type':'code','id':'wpm-augmentation','execution_count':None,'metadata':{},'outputs':[],'source':source.splitlines(True)}]}
atomic_json(kernel/'notebook.ipynb',notebook)
preflight={k:v for k,v in payload.items() if k!='sources'}
preflight.update(passed=True,notebook_sha256=sha(kernel/'notebook.ipynb'),train_clips=4502,dev_clips=534,epochs=4,
                 learning_rate=2e-5,effective_batch=16,single_gpu=True,hard_wall_seconds=21600,
                 original_pretrained_initialization=True,public_training_audio=False,dev_training_audio=False,
                 validation='Full2030/48skip,Ruff836;mount3,Ruff2;pinned C integration CPU smoke PASS')
atomic_json(job/'cpu-preflight.json',preflight)
with locked(BUS/'B2C.json'):
    data=load(BUS/'B2C.json');data['updated']=now().isoformat()
    data['dataset_proposals'][request['id']].update(status='CPU_PASS_READY_TO_LAUNCH',job=JOB,
        preflight=str(job/'cpu-preflight.json'),B_commit=payload['B_commit'],
        account_plan='First idle B account after B1-B4 and short C requests; acc20 can finish overnight before B4 Saturday07:05',
        launch='Not launched; original-pretrained W-PM, four epochs, six-hour hard wall')
    atomic_json(BUS/'B2C.json',data)
print(json.dumps({'job':JOB,'status':'CPU_PASS','train_clips':4502,'dev_clips':534,'epochs':4,'single_gpu':True}))
