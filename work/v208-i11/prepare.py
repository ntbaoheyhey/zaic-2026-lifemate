import base64,hashlib,json,lzma
from pathlib import Path
repo=Path('.');code_repo=repo/'.worktrees/train';job=repo/'kaggle/jobs/v20-i11-liger-b-01'
assert not job.exists()
sha=lambda x:hashlib.sha256(x).hexdigest()
parent_path=repo/'kaggle/jobs/v20-f1-b-01/plan.local.json';parent=json.loads(parent_path.read_text())
baseline=json.loads((repo/'kaggle/jobs/v20-i10-merge-cache-b-01/plan.local.json').read_text())
files={name:base64.b64decode(value) for name,value in parent['files'].items() if not name.startswith('bundle/evaluation/')}
for name in list(files):
 if name.startswith(('scripts/','src/')):files[name]=(code_repo/name).read_bytes()
for name in ('v208_liger_probe.py',):
 files['scripts/'+name]=(code_repo/'scripts'/name).read_bytes()
config=json.loads(files['bundle/config.json'])
config.update(job=job.name,initiative='I11',training=False,backward_only=True,optimizer_updates=0)
files['bundle/config.json']=json.dumps(config).encode()
assert len(config['source_ids'])==100
wheel_name='vendor/liger_kernel-0.8.5-py3-none-any.whl'
files[wheel_name]=(repo/'work/v208-liger/liger_kernel-0.8.5-py3-none-any.whl').read_bytes()
assert sha(files[wheel_name])=='60789cd576af073ab9b192b570d2597fd0cdad489cd62fb44fb16256d43754c9'
plan={k:baseline[k] for k in ('model','template_sha256','adapter_sha256','base_pins')}
plan['packages']={**baseline['packages'],'liger-kernel':'0.8.5'}
plan.update(job=job.name,authorization='USER PRE-APPROVED v20.6',initiative='I11',
 training=False,backward_only=True,optimizer_updates=0,hard_wall_seconds=2700,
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
try:code=process.wait(timeout=max(1,2660-(time.monotonic()-started)))
except subprocess.TimeoutExpired:
 os.killpg(process.pid,signal.SIGTERM)
 try:process.wait(timeout=5)
 except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait()
 code=124
Path('/kaggle/working/wall-result.json').write_text(json.dumps({{'exit_code':code,'elapsed_seconds':time.monotonic()-started,'hard_budget_seconds':2700}}))
if code:raise RuntimeError('Preserve partial I11 diagnostic evidence')
'''
compile(code,'i11-notebook','exec')
notebook={'cells':[{'cell_type':'code','execution_count':None,'metadata':{},'outputs':[],'source':code.splitlines(True)}],
 'metadata':{'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'}},'nbformat':4,'nbformat_minor':4}
(job/'kernel').mkdir(parents=True);(job/'input').mkdir()
(job/'plan.local.json').write_bytes(raw);(job/'input/fit-plan.lzma').write_bytes(packed);(job/'input/fit-worker.py').write_bytes(worker)
nb=(json.dumps(notebook)+'\n').encode();(job/'kernel/notebook.ipynb').write_bytes(nb)
report={'authorization':plan['authorization'],'job':job.name,'arm':'I11','estimate_hours':0.75,'hard_wall_seconds':2700,
 'notebook_sha256':sha(nb),'plan_sha256':sha(raw),'worker_sha256':sha(worker),
 'training':False,'backward_only':True,'optimizer_updates':0,'private_inputs':True,
 'notebook_bytes':len(nb),'pins':len(files),'pairs':6,'train_sources':100}
(job/'preflight.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report))
