"""Build a bounded private R2 training notebook only after the data audit passes."""
import ast,base64,gzip,hashlib,json,math
from pathlib import Path
from v19_train_core import source_weights,validate_rows

repo=Path.cwd();b=repo/'outputs/handoff/v19';corpus=b/'r2-original-proposal-v193-01'
# Finalization, including paraphrase audit, must be completed separately.
audit=json.loads((corpus/'final-audit.json').read_text())
assert audit['training_ready'] and audit['manual_semantic_gate'] and audit['heldout_overlap']==0
pairs=corpus/'pairs.jsonl';config_path=corpus/'config.json'
rows=[json.loads(x) for x in pairs.read_text().splitlines()];config=json.loads(config_path.read_text());validate_rows(rows,config)
assert len(rows)<=640 and config['optimizer_updates']==math.ceil(len(rows)/8)
assert audit['pairs_sha256']==hashlib.sha256(pairs.read_bytes()).hexdigest()
weights=source_weights(rows,config);assert abs(sum(weights)-len(rows))<1e-8
jobid='v193-r2-original-pilot-01';job=repo/'outputs/kaggle'/jobid
assert not (b/(jobid+'-launch/claim.json')).exists();(job/'kernel').mkdir(parents=True,exist_ok=True);(job/'upload').mkdir(exist_ok=True)
files={'pairs.jsonl':pairs.read_bytes(),'config.json':config_path.read_bytes(),'models.json':(repo/'configs/models.json').read_bytes()}
# Embed the actual trainer's Python import closure and library source, no raw data/state files.
queue=['v15_train_cuda','download_cuda_models'];seen=set()
while queue:
 name=queue.pop()
 if name in seen:continue
 seen.add(name);p=repo/'scripts'/f'{name}.py'
 if not p.exists():continue
 files['scripts/'+p.name]=p.read_bytes()
 for n in ast.walk(ast.parse(p.read_text())):
  if isinstance(n,ast.ImportFrom) and n.module:queue.append(n.module.split('.')[0])
  elif isinstance(n,ast.Import):queue.extend(x.name.split('.')[0] for x in n.names)
for p in (repo/'src/lifemate').glob('*.py'):files['src/lifemate/'+p.name]=p.read_bytes()
sha=lambda data:hashlib.sha256(data).hexdigest()
for n,v in files.items():
 if n.endswith('.py'):compile(v,n,'exec')
manifest={'kind':'v193-r2-training','files_sha256':{n:sha(v) for n,v in files.items()}}
files['research-manifest.json']=json.dumps(manifest,indent=2).encode()
source=f'''import os,sys,subprocess,json,base64,gzip,hashlib,time
from pathlib import Path
started=time.monotonic();work=Path('/kaggle/working');stage=Path('/kaggle/temp/{jobid}');stage.mkdir(parents=True);bundle=stage/'bundle';bundle.mkdir()
os.environ.update(PYTHONDONTWRITEBYTECODE='1',TOKENIZERS_PARALLELISM='false')
files={ {n:base64.b64encode(gzip.compress(v,mtime=0)).decode() for n,v in files.items()}!r}
pins={ {n:sha(v) for n,v in files.items()}!r}
for n,encoded in files.items():
 p=bundle/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(gzip.decompress(base64.b64decode(encoded)));assert hashlib.sha256(p.read_bytes()).hexdigest()==pins[n]
config=json.loads((bundle/'config.json').read_text())
(work/'input-provenance.json').write_text(json.dumps({{'files_sha256':pins,'selection_sha256':{sha((corpus/'selection.json').read_bytes())!r},'audit_sha256':{sha((corpus/'final-audit.json').read_bytes())!r},'training_targets_only':True,'evaluation_labels_uploaded':False,'initial_or_final_states_uploaded':False}},indent=2))
with (work/'install.log').open('x') as log:
 subprocess.run([sys.executable,'-m','pip','uninstall','-y','torchao','flash-linear-attention','fla-core','causal-conv1d'],stdout=log,stderr=subprocess.STDOUT,check=True)
 subprocess.run([sys.executable,'-m','pip','install','--only-binary=:all:',*[k+'=='+v for k,v in config['versions'].items()]],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=1500)
env=dict(os.environ,PYTHONPATH=str(bundle/'scripts')+os.pathsep+str(bundle/'src'))
model=stage/'model'
with (work/'download.log').open('x') as log:
 subprocess.run([sys.executable,str(bundle/'scripts/download_cuda_models.py'),'--model','qwen3.5-4b','--output',str(model),'--registry',str(bundle/'models.json')],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=1500)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
pin_path=model/'download-manifest.json';pin=json.loads(pin_path.read_text());pin['files_sha256']={{p.name:sha(p) for p in model.iterdir() if p.is_file() and p.name!=pin_path.name}};pin_path.write_text(json.dumps(pin,indent=2))
(work/'base-source.json').write_text(json.dumps(pin,indent=2))
env.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
with (work/'training.log').open('x') as log:
 subprocess.run([sys.executable,str(bundle/'scripts/v15_train_cuda.py'),'--bundle',str(bundle),'--model',str(model),'--output',str(work/'training'),'--through-epoch','1','--seconds','10800'],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=max(1,14100-(time.monotonic()-started)))
sys.path.insert(0,str(bundle/'scripts'))
from v19_train_core import validate_completion
record=json.loads((work/'training/run.json').read_text())
validate_completion(record,config)
complete=True
(work/'training-completion.json').write_text(json.dumps({{'complete':complete,'status':record['status'],'progress':record['progress'],'planned_updates':config['optimizer_updates'],'selection_rule':'Only the final complete single-pass checkpoint is eligible for R2 evaluation;no step selection by public score','quality_measured':False}},indent=2))
if not complete:raise RuntimeError('Incomplete or skipped-update R2 pilot; no automatic continuation')
'''
compile(source,'runner','exec')
outer=f'''import os,sys,subprocess,signal,json,time
from pathlib import Path
started=time.monotonic();source={source!r}
p=Path('/kaggle/temp/r2_runner.py');p.parent.mkdir(parents=True,exist_ok=True);p.write_text(source)
process=subprocess.Popen([sys.executable,str(p)],start_new_session=True)
try:code=process.wait(timeout=14340)
except subprocess.TimeoutExpired:
 os.killpg(process.pid,signal.SIGTERM)
 try:process.wait(timeout=5)
 except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait()
 code=124
Path('/kaggle/working/wall-result.json').write_text(json.dumps({{'exit_code':code,'elapsed_seconds':time.monotonic()-started,'hard_budget_seconds':14400,'complete':code==0}}))
if code:raise RuntimeError('Bounded R2 failed or incomplete; checkpoints preserved remotely')
'''
compile(outer,'notebook','exec')
nb={'cells':[{'cell_type':'code','execution_count':None,'metadata':{},'outputs':[],'source':outer.splitlines(True)}],'metadata':{'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'}},'nbformat':4,'nbformat_minor':4}
(job/'kernel/notebook.ipynb').write_text(json.dumps(nb,indent=2)+'\n')
meta=json.loads((repo/'outputs/kaggle/v19-fc44-grounded-01/kernel/kernel-metadata.json').read_text());meta.update(id='<KAGGLE_OWNER>/zaic26-'+jobid,title='ZAIC26 '+jobid,dataset_sources=[],kernel_sources=[])
(job/'kernel/kernel-metadata.json').write_text(json.dumps(meta,indent=2)+'\n');(job/'upload/dataset-metadata.json').write_text('{}\n')
pre={'job':jobid,'training_sources':len(config['sources']),'training_decisions':len(rows),'optimizer_updates':config['optimizer_updates'],'all_layer_rank':64,'source_balance':config['source_balance'],'hard_wall_seconds':14340,'training_seconds':10800,'estimate_hours':4.0,'evaluation_labels_uploaded':False,'initial_or_final_states_uploaded':False,'heldout_overlap':0,'notebook_sha256':sha((job/'kernel/notebook.ipynb').read_bytes()),'files_sha256':pins if 'pins' in globals() else {n:sha(v) for n,v in files.items()},'audit_sha256':sha((corpus/'final-audit.json').read_bytes()),'gate':'Complete one-pass final checkpoint,0skipped updates;A152>=34.393463,0errors,S2disasterlimits;onepublic>=33.25 with replication rule;U11 selector disabled'}
(job/'preflight.json').write_text(json.dumps(pre,indent=2)+'\n');print(json.dumps({k:v for k,v in pre.items() if k!='files_sha256'}))
