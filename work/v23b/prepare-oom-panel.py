import base64,hashlib,json,zlib
from pathlib import Path
from kaggle_common import BUS,load,sha,atomic_json,locked,now
JOB='v23b-wpl-oom-parity-03'
job=Path('kaggle/jobs')/JOB
assert not (Path('outputs/kaggle')/JOB/'launch/push-attempt.json').exists()
parent=Path('kaggle/jobs/v23b-c1178-wpl-all-public-01')
plan=load(parent/'p1-plan.local.json')
trace=Path('outputs/kaggle/v23b-c1178-wpl-all-public-01/collected/p1/public.traces.jsonl')
rows=[json.loads(line) for line in trace.read_text().splitlines()]
failed=[r['id'] for r in rows if r.get('execution_error')]
assert len(failed)==3
ok=[r for r in rows if not r.get('execution_error') and not r.get('timed_out')]
# Ten largest-history successful inputs and ten hash-selected remaining inputs.
long=sorted(ok,key=lambda r:(-len(r['asr_segments']),r['id']))[:10]
seen={r['id'] for r in long}
rest=sorted((r for r in ok if r['id'] not in seen),key=lambda r:hashlib.sha256(r['id'].encode()).hexdigest())[:10]
parity=[r['id'] for r in long+rest]
selected=set(failed+parity)|{r['id'] for r in rows[-192:]}
ids=[r['id'] for r in rows if r['id'] in selected]
panel={'samples':len(ids),'original_panel_samples':23,'sequence_tail_samples':192,'ids':ids,'failed_ids':failed,'parity_ids':parity,'selection':'Original 23-input panel plus the last192 original shard inputs, all in original order. Restore allocation history before original errors; baseline uses original physical GPU1.','source_trace_sha256':sha(trace),'training':False,'promotion':False}
(job/'kernel').mkdir(parents=True,exist_ok=True)
atomic_json(job/'panel.local.json',panel)
fixed=Path('scripts/v22_release_asr.py').read_bytes()
worker=Path('work/v23b/oom-panel-worker.py').read_bytes()
assert fixed!=base64.b64decode(plan['files']['scripts/v22_release_asr.py'])
pre={'job':JOB,'time':now().isoformat(),'criterion':'baseline reproduces all3 original OOMs;fixed0errors/0timeouts on195inputs;original20parity exact vs baseline+retained and all192 formerly successful transcript sequences exact vs retained;unchanged LLM/spec','samples':len(ids),'parity_samples':20,'failed_samples':3,'wall_seconds':3600,'physical_gpu_hour_cap':2,'panel':panel,'parent_plan_sha256':sha(parent/'p1-plan.local.json'),'packed_sha256':sha(parent/'input/p1-plan.zlib'),'fixed_asr_source_sha256':hashlib.sha256(fixed).hexdigest(),'baseline_asr_source_sha256':plan['pins']['scripts/v22_release_asr.py'],'worker_sha256':hashlib.sha256(worker).hexdigest(),'source_worker_sha256':sha(parent/'input/public-worker.py'),'manifest_sha256':sha(parent/'input/p1-manifest.json'),'training':False,'promotion':False}
code=r'''import base64,hashlib,importlib.util,json,os,signal,subprocess,sys,time,zlib
from pathlib import Path
started=time.monotonic()
pre=PRE_LITERAL
fixed=base64.b64decode(FIX_LITERAL);worker=base64.b64decode(WORKER_LITERAL)
assert hashlib.sha256(fixed).hexdigest()==pre['fixed_asr_source_sha256']
assert hashlib.sha256(worker).hexdigest()==pre['worker_sha256']
sources=[p for p in Path('/kaggle/input').rglob('p1-plan.zlib') if hashlib.sha256(p.read_bytes()).hexdigest()==pre['packed_sha256']]
assert len(sources)==1
source=sources[0].parent
original=json.loads(zlib.decompress(sources[0].read_bytes()))
raw=(source/'public-worker.py').read_bytes();assert hashlib.sha256(raw).hexdigest()==pre['source_worker_sha256']
worker_path=Path('/kaggle/temp/original-public-worker.py');worker_path.parent.mkdir(parents=True,exist_ok=True);worker_path.write_bytes(raw)
s=importlib.util.spec_from_file_location('original_worker',worker_path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);m.validate_plan(original)
work=Path('/kaggle/working');panel=work/'panel.json';panel.write_text(json.dumps(pre['panel']))
script=Path('/kaggle/temp/oom-panel-worker.py');script.write_bytes(worker)
with (work/'install.log').open('x') as log:
 subprocess.run([sys.executable,'-m','pip','uninstall','-y','torchao','causal-conv1d'],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=120)
 subprocess.run([sys.executable,'-m','pip','install','--only-binary=:all:']+[k+'=='+v for k,v in original['packages'].items()],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=900)
stages=[]
for arm in ['baseline','fixed']:
 stage=Path('/kaggle/temp')/('oom-'+arm);stage.mkdir()
 for name,encoded in original['files'].items():
  target=stage/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(base64.b64decode(encoded))
 m.stage_public_input('/kaggle/input',stage/'public-input',original)
 manifest=(source/'p1-manifest.json').read_bytes();assert hashlib.sha256(manifest).hexdigest()==pre['manifest_sha256']
 (stage/'public-input/manifest.json').write_bytes(manifest)
 if arm=='fixed':
  (stage/'scripts/v22_release_asr.py').write_bytes(fixed)
  ref=json.loads((stage/'reference.json').read_text());ref['source_sha256']['scripts/v22_release_asr.py']=pre['fixed_asr_source_sha256']
  (stage/'reference.json').write_text(json.dumps(ref,indent=2)+'\n')
 stages.append(stage)
sys.path[:0]=[str(stages[0]/'scripts'),str(stages[0]/'src')]
from v208_g1_eval_worker import locate_training,stage_asr
from v20_model_download import download_model
base=Path('/kaggle/temp/oom-base')
download_model(original['model'],base,min(started+3200,time.monotonic()+900))
processes=[];logs=[]
try:
 for i,(arm,stage) in enumerate(zip(['baseline','fixed'],stages)):
  spec=json.loads((stage/'spec.json').read_text())
  training=locate_training('/kaggle/input',spec,flat_destination=stage/'training')
  asr=stage_asr('/kaggle/input',stage/'asr',spec['asr_sha256'])
  out=work/arm;out.mkdir()
  command=[sys.executable,'-u',str(script),'--arm',arm]
  for key,value in {'stage':stage,'base':base,'training':training,'asr':asr,'panel':panel,'output':out/'panel.jsonl'}.items():command+=['--'+key,str(value)]
  env=dict(os.environ,CUDA_VISIBLE_DEVICES=str(1-i),PYTHONPATH=str(stage/'scripts')+os.pathsep+str(stage/'src'),HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',TOKENIZERS_PARALLELISM='false',PYTHONDONTWRITEBYTECODE='1')
  log=(out/'panel.log').open('x');logs.append(log)
  processes.append(subprocess.Popen(command,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True))
 for process in processes:
  code=process.wait(timeout=max(1,3500-(time.monotonic()-started)))
  assert code==0,'Diagnostic worker failed;retain evidence'
finally:
 for process in processes:
  if process.poll() is None:os.killpg(process.pid,signal.SIGTERM);process.wait()
 for log in logs:log.close()
(work/'complete.json').write_text(json.dumps({'elapsed':time.monotonic()-started,'training':False,'promotion':False,'preflight':pre}))
print('MEMORY_PANEL_COMPLETE',flush=True)
'''
code=code.replace('PRE_LITERAL',repr(pre)).replace('FIX_LITERAL',repr(base64.b64encode(fixed).decode())).replace('WORKER_LITERAL',repr(base64.b64encode(worker).decode()))
compile(code,JOB,'exec')
atomic_json(job/'kernel/notebook.ipynb',{'nbformat':4,'nbformat_minor':5,'metadata':{'kernelspec':{'name':'python3','language':'python','display_name':'Python 3'}},'cells':[{'cell_type':'code','id':'memory-regression','execution_count':None,'metadata':{},'outputs':[],'source':code.splitlines(True)}]})
pre['notebook_sha256']=sha(job/'kernel/notebook.ipynb');atomic_json(job/'cpu-preflight.json',pre)
with locked(BUS/'B-NOW.md'):
 p=BUS/'B-NOW.md';lines=p.read_text().splitlines();lines=[('OOM pilot INTENT acc20 '+JOB+':<=2GPUh;195inputs incl original23+last192;baselineGPU1;<=2GPUh;0fixederrors/192byteexact.' if x.startswith('OOM pilot') else x) for x in lines];lines[-1]='Updated: '+now().isoformat();p.write_text('\n'.join(lines)+'\n')
print(json.dumps({'job':JOB,'samples':len(ids),'parity':20,'criterion':pre['criterion'],'notebook_bytes':(job/'kernel/notebook.ipynb').stat().st_size}))
