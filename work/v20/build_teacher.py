import ast,base64,hashlib,json,lzma,os,sys
from pathlib import Path
sys.path[:0]=['.worktrees/train/scripts','.worktrees/train/src']
from v20_teacher import public_task,rewrite_request
root=Path(os.environ['LIFEMATE_DATA_ROOT']);code=Path('.worktrees/train');out=Path('outputs/handoff/v20/g2-teacher-pilot-01');bundle=out/'bundle';bundle.mkdir(exist_ok=False)
load=lambda p:json.loads(Path(p).read_text())
sha=lambda b:hashlib.sha256(b).hexdigest()
tasks=load('outputs/handoff/v20/g2-manifest-01/tasks.json')
selected=[]
for panel in ['train','public']:
 ranked=sorted([t for t in tasks if t['runtime_panel']==panel],key=lambda t:sha(('v20-teacher-pilot:'+t['id']).encode()))
 selected+=ranked[:25]
assert len(selected)==50 and len({t['id'] for t in selected})==50
(out/'reference.local.json').write_text(json.dumps(selected,ensure_ascii=False))
files={'bundle/tasks.json':json.dumps([public_task(t) for t in selected],ensure_ascii=False).encode(),'bundle/rewrite-requests.json':json.dumps([rewrite_request(t) for t in selected],ensure_ascii=False).encode(),'bundle/teacher.json':Path('work/v20/teacher-readiness.json').read_bytes()}
for panel,split in [('train','train'),('public','public_test')]:
 files[f'bundle/{panel}/catalog.json']=(root/split/(split+'_tools_catalog.json')).read_bytes()
 for p in (root/split/'zaic_tools').rglob('*.py'):files['bundle/'+panel+'/zaic_tools/'+str(p.relative_to(root/split/'zaic_tools'))]=p.read_bytes()
pending=['v20_teacher'];seen=set()
while pending:
 name=pending.pop();p=code/'scripts'/(name+'.py')
 if name in seen or not p.exists():continue
 seen.add(name);files['scripts/'+name+'.py']=p.read_bytes()
 for n in ast.walk(ast.parse(p.read_text())):
  if isinstance(n,ast.ImportFrom) and n.module:pending.append(n.module.split('.')[0])
  if isinstance(n,ast.Import):pending.extend(x.name.split('.')[0] for x in n.names)
for rel,b in files.items():
 if rel.startswith('bundle/'):
  p=out/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
config=load('work/v20/teacher-readiness.json');jobid='v20-g2-teacher-pilot-01';job=Path('kaggle/jobs')/jobid;(job/'kernel').mkdir(parents=True,exist_ok=False)
plan={'job':jobid,'model':config,'files':{k:base64.b64encode(v).decode() for k,v in files.items()},'pins':{k:sha(v) for k,v in files.items()}}
worker='''import base64,hashlib,json,os,subprocess,sys,time
from pathlib import Path
p=json.loads(Path(sys.argv[1]).read_text());stage=Path('/kaggle/temp')/p['job'];stage.mkdir(exist_ok=False);out=Path('/kaggle/working')
for name,value in p['files'].items():
 b=base64.b64decode(value);assert hashlib.sha256(b).hexdigest()==p['pins'][name]
 target=stage/name;assert target.resolve().is_relative_to(stage);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(b)
with (out/'install.log').open('x') as log:
 subprocess.run([sys.executable,'-m','pip','uninstall','-y','torchao'],check=True,stdout=log,stderr=subprocess.STDOUT,timeout=90)
 subprocess.run([sys.executable,'-m','pip','install','--only-binary=:all:','vllm=='+p['model']['vllm_version']],check=True,stdout=log,stderr=subprocess.STDOUT,timeout=720)
from huggingface_hub import snapshot_download
base=stage/'model';snapshot_download(p['model']['repo_id'],revision=p['model']['revision'],local_dir=base,allow_patterns=['*.json','*.safetensors','*.jinja','*.txt'])
(out/'input-provenance.json').write_text(json.dumps({'pins':p['pins'],'model':p['model'],'slots':50,'evaluation_labels_uploaded':False,'reference_hashes_uploaded':False}))
env=dict(os.environ,HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',PYTHONPATH=str(stage/'scripts'),VLLM_WORKER_MULTIPROC_METHOD='spawn')
subprocess.run([sys.executable,str(stage/'scripts/v20_teacher.py'),'run','--bundle',str(stage/'bundle'),'--model',str(base),'--output',str(out/'pilot')],env=env,check=True)
'''
compile(worker,'teacher_worker','exec');payload=base64.b64encode(lzma.compress(json.dumps({'plan':plan,'worker':worker}).encode())).decode()
outer=f'''import base64,json,lzma,os,signal,subprocess,sys,time
from pathlib import Path
start=time.monotonic();p=json.loads(lzma.decompress(base64.b64decode({payload!r})))
worker=Path('/kaggle/temp/v20_teacher_worker.py');worker.write_text(p['worker']);plan=Path('/kaggle/temp/v20_teacher_plan.json');plan.write_text(json.dumps(p['plan']))
process=subprocess.Popen([sys.executable,str(worker),str(plan)],start_new_session=True)
try:code=process.wait(timeout=1760)
except subprocess.TimeoutExpired:
 os.killpg(process.pid,signal.SIGTERM)
 try:process.wait(timeout=5)
 except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait()
 code=124
Path('/kaggle/working/wall-result.json').write_text(json.dumps({{'exit_code':code,'seconds':time.monotonic()-start,'hard_budget_seconds':1800,'complete':code==0}}))
if code:raise RuntimeError('Teacher pilot incomplete; preserve partial evidence')
'''
compile(outer,'notebook','exec');nb={'cells':[{'cell_type':'code','execution_count':None,'metadata':{},'outputs':[],'source':outer.splitlines(True)}],'metadata':{'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'}},'nbformat':4,'nbformat_minor':4}
(job/'kernel/notebook.ipynb').write_text(json.dumps(nb,indent=2)+'\n')
(job/'kernel/kernel-metadata.json').write_text(json.dumps({'id':'<KAGGLE_OWNER>/zaic26-'+jobid,'title':'ZAIC26 '+jobid,'code_file':'notebook.ipynb','language':'python','kernel_type':'notebook','is_private':True,'enable_gpu':True,'enable_internet':True,'dataset_sources':[],'kernel_sources':[],'competition_sources':[]}))
receipt={'job':jobid,'variant':'G2-teacher-pilot','estimate_hours':.5,'budget_parent':'G2-c batch1 cap4h','hard_wall_seconds':1800,'slots':50,'rewrite_slots':100,'evaluation_labels_uploaded':False,'final_states_uploaded':False,'reference_hashes_uploaded':False,'notebook_sha256':sha((job/'kernel/notebook.ipynb').read_bytes()),'notebook_bytes':(job/'kernel/notebook.ipynb').stat().st_size,'files_sha256':plan['pins'],'reference_local_sha256':sha((out/'reference.local.json').read_bytes()),'status':'prepared'}
for p in [job/'preflight.json',out/'preflight.json']:p.write_text(json.dumps(receipt,indent=2)+'\n')
assert receipt['notebook_bytes']<1000000
print(json.dumps({k:v for k,v in receipt.items() if k!='files_sha256'}))
