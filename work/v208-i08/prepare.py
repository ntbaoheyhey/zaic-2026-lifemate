"""Seal the train-only I08 comparison without touching any running fit inputs."""
import base64,hashlib,json,lzma
from pathlib import Path
repo=Path.cwd()
job=repo/'kaggle/jobs/v20-i08-merge-b-01'
assert not job.exists()
sha=lambda b:hashlib.sha256(b).hexdigest()
old=json.loads((repo/'kaggle/jobs/v20-g0-b-03/plan.local.json').read_text())
files={k:base64.b64decode(v) for k,v in old['files'].items()}
config=json.loads(files['bundle/config.json'])
eval_config=json.loads(files['bundle/evaluation/config.json'])
ids=sorted(eval_config['panels']['train100'], key=lambda x:sha(('v208-i08:'+x).encode()))[:20]
assert len(set(ids))==20 and not set(ids)&set(json.loads((repo/'outputs/handoff/v20/g1-manifest-01/manifest.json').read_text())['excluded_ancestry'])
config.update(job=job.name,probe_ids=ids,initiative='I08',training=False)
files['bundle/config.json']=json.dumps(config).encode()
del files['bundle/messages.jsonl']
visible=[json.loads(row) for row in files['bundle/evaluation/data/train/train.jsonl'].splitlines()]
visible={r['id']:{k:v for k,v in r.items() if k in {'id','context','history','audio_text'}} for r in visible}
files['bundle/evaluation/data/train/train.jsonl']=''.join(json.dumps(visible[sid])+'\n' for sid in ids).encode()
assert all(set(visible[sid])<={'id','context','history','audio_text'} for sid in ids)
for name in list(files):
 if name.startswith('bundle/evaluation/data/train/train_environment/') and name.split('/')[5] not in ids:
  del files[name]
 elif name.startswith(('scripts/','src/')):
  files[name]=(repo/name).read_bytes()
for name in ('scripts/v208_merge_probe.py','scripts/v208_merge_worker.py'):
 files[name]=(repo/name).read_bytes()
training=json.loads((repo/'outputs/kaggle/v20-g0-b-03/collected/fit/training.json').read_text())
provenance=json.loads((repo/'outputs/kaggle/v20-g0-b-03/collected/input-provenance.json').read_text())
plan={k:old[k] for k in ('model','packages','template_sha256')}
plan.update(job=job.name,authorization='USER PRE-APPROVED v20.6',initiative='I08',training=False,hard_wall_seconds=2700,
 adapter_sha256=training['adapter_sha256'],base_pins=provenance['base_pins'],
 files={k:base64.b64encode(v).decode() for k,v in files.items()},pins={k:sha(v) for k,v in files.items()})
raw=json.dumps(plan).encode();packed=lzma.compress(raw,preset=6)
worker=(repo/'scripts/v208_merge_worker.py').read_bytes()
(job/'kernel').mkdir(parents=True)
(job/'input').mkdir()
(job/'plan.local.json').write_bytes(raw)
(job/'input/fit-plan.lzma').write_bytes(packed)
(job/'input/fit-worker.py').write_bytes(worker)
code=f'''import base64,hashlib,json,lzma,os,signal,subprocess,sys,time
from pathlib import Path
started=time.monotonic()
raw=lzma.decompress(base64.b64decode({base64.b64encode(packed).decode()!r}))
worker_bytes=base64.b64decode({base64.b64encode(worker).decode()!r})
if hashlib.sha256(raw).hexdigest()!={sha(raw)!r}:raise ValueError('Plan changed')
if hashlib.sha256(worker_bytes).hexdigest()!={sha(worker)!r}:raise ValueError('Worker changed')
plan=Path('/kaggle/working/fit-plan.json');plan.write_bytes(raw)
worker=Path('/kaggle/working/fit-worker.py');worker.write_bytes(worker_bytes)
process=subprocess.Popen([sys.executable,str(worker),'--plan',str(plan)],start_new_session=True)
try:code=process.wait(timeout=max(1,2660-(time.monotonic()-started)))
except subprocess.TimeoutExpired:
 os.killpg(process.pid,signal.SIGTERM)
 try:process.wait(timeout=5)
 except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait()
 code=124
Path('/kaggle/working/wall-result.json').write_text(json.dumps({{'exit_code':code,'elapsed_seconds':time.monotonic()-started,'hard_budget_seconds':2700}}))
if code:raise RuntimeError('Preserve I08 paired partial evidence')
'''
notebook={'cells':[{'cell_type':'code','execution_count':None,'metadata':{},'outputs':[],'source':code.splitlines(keepends=True)}],
 'metadata':{'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},'language_info':{'name':'python','version':'3.11.0'}},'nbformat':4,'nbformat_minor':5}
(job/'kernel/notebook.ipynb').write_text(json.dumps(notebook))
pre={'authorization':'USER PRE-APPROVED v20.6','job':job.name,'arm':'I08','sources':20,'hard_wall_seconds':2700,'estimate_hours':0.75,
 'notebook_sha256':sha((job/'kernel/notebook.ipynb').read_bytes()),'plan_sha256':sha(raw),'worker_sha256':sha(worker),'file_pins':len(files),
 'single_gpu_per_process':True,'evaluation_labels_uploaded':False,'final_states_uploaded':False,'training':False,'heldout_overlap':0,'ids':ids}
(job/'preflight.json').write_text(json.dumps(pre,indent=2)+'\n')
print(json.dumps({k:v for k,v in pre.items() if k!='ids'}))
