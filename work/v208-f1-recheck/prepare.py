import base64,hashlib,json,lzma
from pathlib import Path
repo=Path('.');code_repo=repo/'.worktrees/train';job=repo/'kaggle/jobs/v20-f1-i10-eval-01'
assert not job.exists()
sha=lambda x:hashlib.sha256(x).hexdigest()
parent_path=repo/'kaggle/jobs/v20-f1-b-01/plan.local.json';parent=json.loads(parent_path.read_text())
collection=repo/'outputs/kaggle/v20-f1-b-01/collected'
provenance=json.loads((collection/'input-provenance.json').read_text())
training=json.loads((collection/'epoch-006/fit/training.json').read_text())
assert provenance['plan_sha256']==sha(parent_path.read_bytes()) and training['epochs'][-1]['epoch']==6
assert training['epochs'][-1]['sources']==100
files={name:base64.b64decode(value) for name,value in parent['files'].items()}
for name in list(files):
 if name.startswith(('scripts/','src/')):files[name]=(code_repo/name).read_bytes()
for name in ('v208_cache_probe.py','v208_merge_probe.py','v208_fit_recheck.py'):
 files['scripts/'+name]=(code_repo/'scripts'/name).read_bytes()
config=json.loads(files['bundle/config.json'])
config.update(job=job.name,initiative='F1-I10',evaluation_only=True,inference_transform='untied-merge-cache-i10')
files['bundle/config.json']=json.dumps(config).encode()
assert len(config['source_ids'])==100
visible=[json.loads(line) for line in files['bundle/evaluation/data/train/train.jsonl'].splitlines()]
assert all(set(row)<={'id','context','history','audio_text','audio'} for row in visible)
plan={k:parent[k] for k in ('model','packages','template_sha256')}
plan.update(job=job.name,authorization='USER PRE-APPROVED v20.6',initiative='F1-I10',training=False,hard_wall_seconds=9000,
 parent_job=parent['job'],parent_plan_sha256=sha(parent_path.read_bytes()),checkpoint='epoch-006/fit/adapter',
 adapter_sha256=training['adapter_sha256'],base_pins=provenance['base_pins'],
 files={k:base64.b64encode(v).decode() for k,v in files.items()},pins={k:sha(v) for k,v in files.items()})
raw=json.dumps(plan).encode();packed=lzma.compress(raw,preset=6);worker=(code_repo/'scripts/v208_merge_worker.py').read_bytes()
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
try:code=process.wait(timeout=max(1,8960-(time.monotonic()-started)))
except subprocess.TimeoutExpired:
 os.killpg(process.pid,signal.SIGTERM)
 try:process.wait(timeout=5)
 except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait()
 code=124
Path('/kaggle/working/wall-result.json').write_text(json.dumps({{'exit_code':code,'elapsed_seconds':time.monotonic()-started,'hard_budget_seconds':9000}}))
if code:raise RuntimeError('Preserve partial F1 evaluation evidence')
'''
compile(code,'f1-recheck-notebook','exec')
notebook={'cells':[{'cell_type':'code','execution_count':None,'metadata':{},'outputs':[],'source':code.splitlines(True)}],
 'metadata':{'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'}},'nbformat':4,'nbformat_minor':4}
(job/'kernel').mkdir(parents=True);(job/'input').mkdir()
(job/'plan.local.json').write_bytes(raw);(job/'input/fit-plan.lzma').write_bytes(packed);(job/'input/fit-worker.py').write_bytes(worker)
nb=(json.dumps(notebook)+'\n').encode();(job/'kernel/notebook.ipynb').write_bytes(nb)
report={'authorization':plan['authorization'],'job':job.name,'arm':'F1-I10','estimate_hours':2.5,'hard_wall_seconds':9000,
 'notebook_sha256':sha(nb),'plan_sha256':sha(raw),'worker_sha256':sha(worker),'parent_job':parent['job'],'epoch':6,
 'training':False,'panels':['teacher-forced','train100','h50'],'private_inputs':True,'notebook_bytes':len(nb),'pins':len(files)}
(job/'preflight.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report))
