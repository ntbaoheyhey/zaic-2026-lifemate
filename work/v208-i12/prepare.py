import base64, hashlib, json, lzma
from pathlib import Path

repo=Path('.')
code_repo=repo/'.worktrees/train'
job=repo/'kaggle/jobs/v20-i12-rejection-b-01'
assert not job.exists()
sha=lambda b:hashlib.sha256(b).hexdigest()
parent_path=repo/'kaggle/jobs/v20-f1-b-01/plan.local.json'
parent=json.loads(parent_path.read_text())
collected=repo/'outputs/kaggle/v20-f1-b-01/collected'
provenance=json.loads((collected/'input-provenance.json').read_text())
training=json.loads((collected/'epoch-006/fit/training.json').read_text())
verdict=json.loads((repo/'outputs/handoff/v20/f1-i10-eval-01-verdict/report.json').read_text())
assert verdict['status']=='PASS'
assert provenance['plan_sha256']==sha(parent_path.read_bytes())
assert training['epochs'][-1]['epoch']==6 and training['epochs'][-1]['sources']==100
files={name:(code_repo/name).read_bytes() for name in parent['files'] if name.startswith(('scripts/','src/'))}
for name in ('v208_cache_probe.py','v208_merge_probe.py','v208_rejection.py'):
    files['scripts/'+name]=(code_repo/'scripts'/name).read_bytes()
bundle=repo/'work/v208-i12/bundle-02'
for path in bundle.rglob('*'):
    if path.is_file():
        files['bundle/'+str(path.relative_to(bundle))]=path.read_bytes()
assert not any(n.endswith(('messages.jsonl','training.jsonl')) for n in files)
plan={k:parent[k] for k in ('model','packages','template_sha256')}
plan.update(job=job.name,authorization='USER PRE-APPROVED v20.6',initiative='I12',training=False,hard_wall_seconds=10800,
    parent_job=parent['job'],parent_plan_sha256=sha(parent_path.read_bytes()),checkpoint='epoch-006/fit/adapter',
    adapter_sha256=training['adapter_sha256'],base_pins=provenance['base_pins'],fit_gate_sha256=sha((repo/'outputs/handoff/v20/f1-i10-eval-01-verdict/report.json').read_bytes()),
    files={k:base64.b64encode(v).decode() for k,v in files.items()},pins={k:sha(v) for k,v in files.items()})
raw=json.dumps(plan).encode();packed=lzma.compress(raw,preset=6)
worker=(code_repo/'scripts/v208_merge_worker.py').read_bytes()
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
try:code=process.wait(timeout=max(1,10760-(time.monotonic()-started)))
except subprocess.TimeoutExpired:
 os.killpg(process.pid,signal.SIGTERM)
 try:process.wait(timeout=5)
 except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait()
 code=124
Path('/kaggle/working/wall-result.json').write_text(json.dumps({{'exit_code':code,'elapsed_seconds':time.monotonic()-started,'hard_budget_seconds':10800}}))
if code:raise RuntimeError('Preserve partial I12 generation evidence')
'''
compile(code,'i12-notebook','exec')
notebook={'cells':[{'cell_type':'code','execution_count':None,'metadata':{},'outputs':[],'source':code.splitlines(True)}],
    'metadata':{'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'}},'nbformat':4,'nbformat_minor':4}
nb=(json.dumps(notebook)+'\n').encode()
assert len(nb)<1_000_000
(job/'kernel').mkdir(parents=True);(job/'input').mkdir()
(job/'plan.local.json').write_bytes(raw);(job/'input/fit-plan.lzma').write_bytes(packed);(job/'input/fit-worker.py').write_bytes(worker)
(job/'kernel/notebook.ipynb').write_bytes(nb)
report={'authorization':plan['authorization'],'job':job.name,'arm':'I12','estimate_hours':3,'hard_wall_seconds':10800,
    'notebook_sha256':sha(nb),'plan_sha256':sha(raw),'worker_sha256':sha(worker),'parent_job':parent['job'],'epoch':6,
    'training':False,'sources':100,'trials':4,'private_inputs':True,'notebook_bytes':len(nb),'pins':len(files)}
(job/'preflight.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report))
