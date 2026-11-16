"""Seal the authorized zero-sample F1/ASR startup probe from retained receipts."""
import base64
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path[:0]=['scripts','src']
from v208_prepare import seal

load=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
output=Path('kaggle/jobs/v20-f1-audio-startup-02')
assert not output.exists()
parent=load('kaggle/jobs/v20-f1-b-01/plan.local.json')
fit=load('outputs/kaggle/v20-f1-b-01/collected/epoch-006/fit/training.json')
parent_root=Path('outputs/kaggle/v20-f1-b-01/collected')
cfg=json.loads(base64.b64decode(parent['files']['bundle/config.json']))
old=load('kaggle/jobs/v20-g1-b02-i10-eval-03/plan.local.json')
spec=json.loads(base64.b64decode(old['files']['spec.json']))
spec.update(job=parent['job'],adapter_directory='epoch-006/fit/adapter',checkpoint_record='epoch-006/fit/training.json',checkpoint_record_sha256=sha(parent_root/'epoch-006/fit/training.json'),adapter_sha256=fit['adapter_sha256'],training_provenance_sha256=sha(parent_root/'input-provenance.json'),base_sha256=load(parent_root/'input-provenance.json')['base_pins'],controller=cfg['controller'],skipped_steps=fit['skipped_steps'],checkpoint_complete=True)
assert spec['inference_transform']=='untied-merge-cache-i10' and spec['alpha']==1
files={n:Path(n).read_bytes() for n in old['files'] if n.startswith(('scripts/','src/'))}
files['scripts/v20_model_download.py']=Path('scripts/v20_model_download.py').read_bytes()
files['scripts/v208_g1_eval_worker.py']=Path('scripts/v208_g1_eval_worker.py').read_bytes()
probe=load('kaggle/jobs/v20-f1-i10-eval-01/plan.local.json')
prefix='bundle/evaluation/data/'
for name,encoded in probe['files'].items():
    if name.startswith(prefix) and ('/zaic_tools/' in name or name.endswith('_tools_catalog.json')):
        files['data/'+name.removeprefix(prefix)]=base64.b64decode(encoded)
for name,encoded in old['files'].items():
    if name.startswith('asr/'):
        files[name]=base64.b64decode(encoded)
files['spec.json']=json.dumps(spec).encode()
cfg.update(job=output.name,authorization='USER-APPROVED v20.10',fit_arm='AUDIO-STARTUP',source_ids=[],epochs=0,learning_rate=0,hard_wall_seconds=900)
files['bundle/config.json']=json.dumps(cfg).encode()
plan={k:old[k] for k in ['model','packages','template_sha256']}
plan.update(job=output.name,authorization='USER-APPROVED v20.10',parent_job=parent['job'],startup_only=True,training=False,hard_wall_seconds=900,evaluation_labels_uploaded=False,final_states_uploaded=False,files={n:base64.b64encode(b).decode() for n,b in files.items()},pins={n:hashlib.sha256(b).hexdigest() for n,b in files.items()})
worker=Path('.worktrees/train/work/v2010-audio/cuda-startup.py').read_bytes()
compile(worker,'audio-startup-worker','exec')
for name,content in files.items():
    assert '/train_environment/' not in name
    assert not name.endswith(('train.jsonl','messages.jsonl','gold.jsonl','audio.jsonl','.wav'))
    if name.endswith('.py'):
        compile(content,name,'exec')
with tempfile.TemporaryDirectory() as directory:
    root=Path(directory)
    for name,content in files.items():
        p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(content)
    code='import sys;sys.path[:0]='+repr([str(root/'scripts'),str(root/'src')])+';from v20_g1_evaluate import G1AudioSample;from v208_g1_eval_worker import locate_training,stage_asr;assert "prepare_language_model" in G1AudioSample.__dict__'
    done=subprocess.run([sys.executable,'-c',code],cwd=root,capture_output=True,text=True)
    assert done.returncode==0,done.stderr
result=seal(plan,worker,output)
(output/'cpu-preflight.json').write_text(json.dumps({'passed':True,'no_sample_inputs':True,'sources':0,'source_imports':True,'fixed_f1_epoch6_hashes':True,'worker_compiles':True,'pins':len(files)},indent=2)+'\n')
print(json.dumps({k:result[k] for k in ['job','arm','estimate_hours','file_pins']}))
