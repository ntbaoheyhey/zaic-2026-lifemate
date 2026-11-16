import ast,base64,hashlib,json,lzma,os,sys
from pathlib import Path
sys.path[:0]=['.worktrees/train/scripts','.worktrees/train/src']
from v20_teacher import public_task
jobid='v20-g2-trajectories-01';out=Path('outputs/handoff/v20/g2-trajectories-01');job=Path('kaggle/jobs')/jobid
assert not out.exists() and not job.exists()
load=lambda p:json.loads(Path(p).read_text());sha=lambda b:hashlib.sha256(b).hexdigest()
tasks=load('outputs/handoff/v20/g2-manifest-01/tasks.json')+load('outputs/handoff/v20/g2-dependency50-01/eligible-tasks.json')
old=load('outputs/handoff/v20/g2-teacher-pilot-01/reference.local.json');excluded={t['id'] for t in old};old_requests={t['visible_input']['request'] for t in old}
selected=[]
for panel in ['train','public']:
 ranked=sorted((t for t in tasks if t['runtime_panel']==panel and t['id'] not in excluded and t['visible_input']['request'] not in old_requests and len(t['reference_calls'])>=2),key=lambda t:sha(('v20-trajectories-01:'+t['id']).encode()))
 assert len(ranked)>=100
 selected+=ranked[:100]
assert len(selected)==200 and len({t['id'] for t in selected})==200 and all(t['training_eligible'] is True for t in selected)
out.mkdir();(out/'reference.local.json').write_text(json.dumps(selected,ensure_ascii=False)+'\n')
config=load('work/v20/teacher-readiness.json');config.update(gpu_verified=True,planned_gpu_hours=2,budget_parent='G2-c batch2 cap4h',trajectory_only=True)
files={'bundle/tasks.json':json.dumps([public_task(t) for t in selected],ensure_ascii=False).encode(),'bundle/teacher.json':json.dumps(config).encode()}
root=Path(os.environ['LIFEMATE_DATA_ROOT'])
for panel,split in [('train','train'),('public','public_test')]:
 files[f'bundle/{panel}/catalog.json']=(root/split/(split+'_tools_catalog.json')).read_bytes()
 for p in (root/split/'zaic_tools').rglob('*.py'):files['bundle/'+panel+'/zaic_tools/'+str(p.relative_to(root/split/'zaic_tools'))]=p.read_bytes()
pending=['v20_teacher'];seen=set()
while pending:
 name=pending.pop();p=Path('.worktrees/train/scripts')/(name+'.py')
 if name in seen or not p.exists():continue
 seen.add(name);files['scripts/'+name+'.py']=p.read_bytes()
 for n in ast.walk(ast.parse(p.read_text())):
  if isinstance(n,ast.ImportFrom) and n.module:pending.append(n.module.split('.')[0])
  if isinstance(n,ast.Import):pending.extend(x.name.split('.')[0] for x in n.names)
for rel,blob in files.items():
 if rel.startswith('bundle/'):
  p=out/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(blob)
plan={'job':jobid,'model':config,'files':{k:base64.b64encode(v).decode() for k,v in files.items()},'pins':{k:sha(v) for k,v in files.items()}}
original=Path('work/v20/build_teacher.py').read_text();tree=ast.parse(original)
worker=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='worker' for t in n.targets))
worker=worker.replace("'slots':50", "'slots':200").replace("str(out/'pilot')],", "str(out/'pilot'),'--trajectories-only'],")
assert '--trajectories-only' in worker and "'slots':200" in worker
compile(worker,'worker','exec')
payload=base64.b64encode(lzma.compress(json.dumps({'plan':plan,'worker':worker}).encode())).decode()
outer="""import base64,json,lzma,os,signal,subprocess,sys,time
from pathlib import Path
start=time.monotonic();p=json.loads(lzma.decompress(base64.b64decode(PAYLOAD)))
worker=Path('/kaggle/temp/v20_teacher_worker.py');worker.parent.mkdir(parents=True,exist_ok=True);worker.write_text(p['worker']);plan=Path('/kaggle/temp/v20_teacher_plan.json');plan.write_text(json.dumps(p['plan']))
process=subprocess.Popen([sys.executable,str(worker),str(plan)],start_new_session=True)
try:code=process.wait(timeout=7140)
except subprocess.TimeoutExpired:
 os.killpg(process.pid,signal.SIGTERM)
 try:process.wait(timeout=5)
 except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait()
 code=124
Path('/kaggle/working/wall-result.json').write_text(json.dumps({'exit_code':code,'seconds':time.monotonic()-start,'hard_budget_seconds':7200,'complete':code==0}))
if code:raise RuntimeError('Trajectory batch incomplete; preserve partial evidence')
""".replace('PAYLOAD',repr(payload))
compile(outer,'notebook','exec');(job/'kernel').mkdir(parents=True)
nb={'cells':[{'cell_type':'code','execution_count':None,'metadata':{},'outputs':[],'source':outer.splitlines(True)}],'metadata':{'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'}},'nbformat':4,'nbformat_minor':4}
(job/'kernel/notebook.ipynb').write_text(json.dumps(nb,indent=2)+'\n')
(job/'kernel/kernel-metadata.json').write_text(json.dumps({'id':'<KAGGLE_OWNER>/zaic26-'+jobid,'title':'ZAIC26 '+jobid,'code_file':'notebook.ipynb','language':'python','kernel_type':'notebook','is_private':True,'enable_gpu':True,'enable_internet':True,'dataset_sources':[],'kernel_sources':[],'competition_sources':[]}))
receipt={'job':jobid,'variant':'G2-trajectories-01','estimate_hours':2.0,'hard_wall_seconds':7200,'budget_parent':'G2-c batch2 cap4h','aggregate_reserved':2.0,'slots':200,'train_app_slots':100,'unseen_app_slots':100,'overlap_prior_teacher_ids':0,'minimum_reference_calls':min(len(t['reference_calls']) for t in selected),'evaluation_labels_uploaded':False,'final_states_uploaded':False,'reference_hashes_uploaded':False,'rewrite_generation':False,'notebook_sha256':sha((job/'kernel/notebook.ipynb').read_bytes()),'notebook_bytes':(job/'kernel/notebook.ipynb').stat().st_size,'files_sha256':plan['pins'],'reference_local_sha256':sha((out/'reference.local.json').read_bytes()),'status':'prepared'}
assert receipt['notebook_bytes']<1000000
for p in [job/'preflight.json',out/'preflight.json']:p.write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps({k:v for k,v in receipt.items() if k!='files_sha256'}))
