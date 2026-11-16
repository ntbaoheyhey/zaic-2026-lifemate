import ast,base64,gzip,hashlib,json
from pathlib import Path
load=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
jobid='v20-g0-r-01';job=Path('kaggle/jobs')/jobid;job.mkdir(parents=True,exist_ok=False);(job/'kernel').mkdir()
training=Path('outputs/kaggle/v193-r2-original-pilot-01/results-core/training');run=load(training/'run.json');name=run['checkpoint'];saved=load(training/name/'progress.json');config=run['provenance']['config']
from v20_train_core import validate_completed_r2
validate_completed_r2(run,config)
spec={'evaluation_policy':'v20-g0-r','training_run_sha256':sha(training/'run.json'),'config_digest':hashlib.sha256(json.dumps(config,sort_keys=True,separators=(',',':')).encode()).hexdigest(),'checkpoint':name,'progress_sha256':sha(training/name/'progress.json'),'adapter_sha256':{n:saved['files_sha256'][n] for n in ['adapter_config.json','adapter_model.safetensors']},'base_sha256':run['provenance']['base_sha256'],'alpha':1.0}
pending=['v20_r2_gold','r2_adapter_audio','submission_entrypoint'];seen=set();files={}
while pending:
 n=pending.pop();p=Path('scripts')/(n+'.py')
 if n in seen or not p.is_file():continue
 seen.add(n);files[str(p)]=p.read_bytes()
 for node in ast.walk(ast.parse(p.read_text())):
  if isinstance(node,ast.ImportFrom) and node.module:pending.append(node.module.split('.')[0])
  if isinstance(node,ast.Import):pending.extend(x.name.split('.')[0] for x in node.names)
for p in Path('src/lifemate').glob('*.py'):files[str(p)]=p.read_bytes()
s=Path('outputs/kaggle/v18-w1-batch-public-p0-02');pre=load(s/'preflight.json');package=load(s/'payload/release/package/package.json');release=load(s/'payload/release/release.json')
gold=Path('outputs/handoff/v20/g0-data-03/evaluation');cfg=load(gold/'config.json');ids=cfg['panels']['h50'];goldfiles={}
for p in gold.rglob('*'):
 if not p.is_file() or '__pycache__' in p.parts:continue
 rel=str(p.relative_to(gold))
 if 'train_environment/' in rel and p.parent.name not in ids:continue
 if rel=='config.json':content=json.dumps({'panels':{'h50':ids},'initial_state_hashes':{k:cfg['initial_state_hashes'][k] for k in ids}}).encode()
 elif rel=='data/train/train.jsonl':
  rows=[json.loads(l) for l in p.read_text().splitlines()];rows=[r for r in rows if r['id'] in ids];assert len(rows)==50
  assert all(set(r)=={'id','audio','audio_text','context','history'} for r in rows)
  content=(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows)).encode()
 else:content=p.read_bytes()
 goldfiles[rel]=content
plan={'job':jobid,'hard_wall_seconds':5400,'r2_spec':spec,'files':{k:base64.b64encode(v).decode() for k,v in files.items()},'file_pins':{k:hashlib.sha256(v).hexdigest() for k,v in files.items()},'gold_files':{k:base64.b64encode(v).decode() for k,v in goldfiles.items()},'gold_pins':{k:hashlib.sha256(v).hexdigest() for k,v in goldfiles.items()},'input_pins':{'archive_pin':pre['archive_sha256'],'release_pin':pre['release_sha256'],'panel_pin':pre['panel_sha256']},'metadata':{'kind':'v20-G0-R-measurement','best_id':jobid,'training_status':'epoch-complete-60-updates-4-skips','template_sha256':sha(s/'payload/release/package/package.json'),'cuda_verified':False,'portal_submission_performed':False},'runtime_packages':{**release['runtime']['packages'],**{k:v for k,v in config['versions'].items() if k!='bitsandbytes'}}}
worker=Path('scripts/v20_g0_r_worker.py').read_text();compile(worker,'worker','exec')
payload=base64.b64encode(gzip.compress(json.dumps({'worker':worker,'plan':plan}).encode(),mtime=0)).decode()
outer=f'''import os,sys,subprocess,signal,json,time,base64,gzip
from pathlib import Path
started=time.monotonic();payload=json.loads(gzip.decompress(base64.b64decode({payload!r})))
p=Path('/kaggle/temp/v20_g0_r_worker.py');p.parent.mkdir(parents=True,exist_ok=True);p.write_text(payload['worker'])
plan=Path('/kaggle/temp/g0-r-plan.json');plan.write_text(json.dumps(payload['plan']))
process=subprocess.Popen([sys.executable,str(p),'--plan',str(plan)],start_new_session=True)
try:code=process.wait(timeout=5360)
except subprocess.TimeoutExpired:
 os.killpg(process.pid,signal.SIGTERM)
 try:process.wait(timeout=5)
 except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait()
 code=124
Path('/kaggle/working/wall-result.json').write_text(json.dumps({{'exit_code':code,'elapsed_seconds':time.monotonic()-started,'hard_budget_seconds':5400,'complete':code==0}}))
if code:raise RuntimeError('G0-R incomplete; retain completed measurements')
'''
compile(outer,jobid,'exec')
nb={'cells':[{'cell_type':'code','execution_count':None,'metadata':{},'outputs':[],'source':outer.splitlines(True)}],'metadata':{'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'}},'nbformat':4,'nbformat_minor':4}
(job/'kernel/notebook.ipynb').write_text(json.dumps(nb,indent=2)+'\n')
claim=next(c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job']=='v193-r2-original-pilot-01')
meta=load(s/'kernel/kernel-metadata.json');meta.update(id='<KAGGLE_OWNER>/zaic26-'+jobid,title='ZAIC26 '+jobid,is_private=True,kernel_sources=[x for x in meta['kernel_sources'] if 'asr' in x]+[claim['kernel_slug']]);assert len(meta['kernel_sources'])==2
(job/'kernel/kernel-metadata.json').write_text(json.dumps(meta,indent=2)+'\n')
receipt={'job':jobid,'variant':'G0-R','estimate_hours':1.5,'hard_wall_seconds':5400,'a152_per_alpha':152,'h50_per_alpha':50,'alphas':[1,0.35],'evaluation_labels_uploaded':False,'final_states_uploaded':False,'notebook_sha256':sha(job/'kernel/notebook.ipynb'),'notebook_bytes':(job/'kernel/notebook.ipynb').stat().st_size,'files_sha256':plan['file_pins'],'training_run_sha256':spec['training_run_sha256'],'source_commit':'63ebdf2','state':'prepared'}
assert receipt['notebook_bytes']<1000000
(job/'preflight.json').write_text(json.dumps(receipt,indent=2)+'\n');(job/'plan.local.json').write_text(json.dumps(plan))
print(json.dumps({k:v for k,v in receipt.items() if k!='files_sha256'}))
