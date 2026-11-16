"""Keep the measured 45.98 inference source and change only ASR pins."""
import argparse,base64,hashlib,json,zlib
from pathlib import Path
from kaggle_common import load,sha,atomic_json
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--all-train',choices=['plain','augmented','wpl'])
args=parser.parse_args()
if args.all_train:
 train_job=load('outputs/handoff/v22/B2A.json')['asr_wpl_all_candidate']['job'] if args.all_train=='wpl' else ('v23b-asr-all-wpm-aug-01' if args.all_train=='augmented' else 'v23b-asr-all-wpm-01')
 if args.all_train=='wpl': assert train_job in [f'v23b-wpl-all-export-{i:02d}' for i in (1,2,3)]
 JOB='v23b-c1178-wpl-all-public-01' if args.all_train=='wpl' else ('v23b-c1178-wpm-all-aug-public-01' if args.all_train=='augmented' else 'v23b-c1178-wpm-all-public-01')
 candidate_path=Path('outputs/handoff/v22')/(train_job+'-inference-candidate.json')
else:
 JOB='v23b-c1178-wpm-aug-public-01'
 candidate_path=Path('outputs/handoff/v22/asr-wpm-aug-inference-candidate.json')
job=Path('kaggle/jobs')/JOB
assert not (Path('outputs/kaggle')/JOB/'launch/push-attempt.json').exists()
folder=job/'input';folder.mkdir(parents=True,exist_ok=True)
record=load(candidate_path)
exportdir=Path(record['metadata_path'])
assert record['status']=='READY_FOR_PUBLIC' and record['public_run_gate_pass'] and record['empty']==0
if args.all_train:
 assert record['job']==train_job and record['train_clips']==5036 and record['public_audio_used_for_training'] is False
 assert record['source_type']=='private_dataset' and record['public20_sanity']=='PASS'
else:
 assert record['cer']<=0.0602
assert record['parameters_conservative']+4411424256<6000000000
old=Path('kaggle/jobs/v22b-c1178-wpm-public-p0-01')
worker=(old/'input/public-worker.py').read_bytes()
(folder/'public-worker.py').write_bytes(worker)
evidence={'authorization':'USER-APPROVED v23.2-B','baseline_public_score':45.98,'source_worker_sha256':sha(folder/'public-worker.py'),'same_llm':True,'same_inference_source':True,'only_effective_change':'ASR W-PM e4 to '+record['name']+' e'+str(record['epoch']),'new_asr_sha256':record['sha256'],'shards':[]}
evidence.update(candidate_path=str(candidate_path),all_train=args.all_train,asr_variant=record.get('variant'))
source_pins=None
for i in (0,1):
 parent=Path(f'kaggle/jobs/v22b-c1178-wpm-public-p{i}-01')
 plan=load(parent/'plan.local.json')
 before=base64.b64decode(plan['files']['spec.json'])
 spec=json.loads(before);oldspec=json.loads(before)
 spec['asr_sha256']=record['files_sha256']
 assert {k:v for k,v in spec.items() if k!='asr_sha256'}=={k:v for k,v in oldspec.items() if k!='asr_sha256'}
 codepins={n:pin for n,pin in plan['pins'].items() if n.startswith(('scripts/','src/'))}
 assert source_pins is None or source_pins==codepins
 source_pins=codepins
 def put(name,content):
  plan['files'][name]=base64.b64encode(content).decode()
  plan['pins'][name]=hashlib.sha256(content).hexdigest()
 put('spec.json',(json.dumps(spec,indent=2)+'\n').encode())
 ref=json.loads(base64.b64decode(plan['files']['reference.json']))
 ref['asr_name']=record['name']  # Reporting metadata only; inference kind and code are unchanged.
 ref['spec_sha256']=plan['pins']['spec.json']
 ref['fit_receipt']=hashlib.sha256(json.dumps(spec,sort_keys=True).encode()).hexdigest()
 put('reference.json',(json.dumps(ref,indent=2)+'\n').encode())
 original_manifest=load(parent/'public-input/manifest.json')
 manifest={**original_manifest,'reference_sha256':plan['pins']['reference.json'],'spec_sha256':plan['pins']['spec.json']}
 assert {k:v for k,v in manifest.items() if k not in {'reference_sha256','spec_sha256'}}=={k:v for k,v in original_manifest.items() if k not in {'reference_sha256','spec_sha256'}}
 atomic_json(folder/f'p{i}-manifest.json',manifest)

 for name in record['files_sha256']:
  if name.endswith('.safetensors'):continue
  assert sha(exportdir/name)==record['files_sha256'][name]
  put('asr/'+name,(exportdir/name).read_bytes())
 plan['job']=JOB+'-p'+str(i)
 assert codepins=={n:pin for n,pin in plan['pins'].items() if n.startswith(('scripts/','src/'))}
 raw=json.dumps(plan).encode();packed=zlib.compress(raw,9)
 (folder/f'p{i}-plan.zlib').write_bytes(packed)
 atomic_json(job/f'p{i}-plan.local.json',plan)
 # Validate using the original worker and original inference modules.
 stage=job/f'cpu-stage-{i}'
 for name,encoded in plan['files'].items():
  target=stage/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(base64.b64decode(encoded))
 import subprocess,sys
 verify="import importlib.util,json,sys;from pathlib import Path;stage=Path(sys.argv[1]);sys.path[:0]=[str(stage/'scripts'),str(stage/'src')];s=importlib.util.spec_from_file_location('frozen_worker',sys.argv[2]);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);plan=json.loads(Path(sys.argv[3]).read_text());m.validate_plan(plan);from v208_public import require_reference;require_reference(json.loads((stage/'reference.json').read_text()),stage/'spec.json',stage);print('Frozen inference validation PASS')"
 subprocess.run([sys.executable,'-c',verify,str(stage),str(folder/'public-worker.py'),str(job/f'p{i}-plan.local.json')],check=True)
 evidence['shards'].append({'index':i,'plan_sha256':hashlib.sha256(raw).hexdigest(),'packed_sha256':hashlib.sha256(packed).hexdigest(),'parent_plan_sha256':sha(parent/'plan.local.json'),'samples':317,'code_files_unchanged':len(codepins),'manifest_sha256':sha(folder/f'p{i}-manifest.json')})
code="""import hashlib,json,os,signal,subprocess,sys,time,zlib
from pathlib import Path
started=time.monotonic()
pins=PINS_LITERAL
matches=[p for p in Path('/kaggle/input').rglob('p0-plan.zlib') if hashlib.sha256(p.read_bytes()).hexdigest()==pins[0]['packed_sha256']]
assert len(matches)==1
source=matches[0].parent
worker_bytes=(source/'public-worker.py').read_bytes()
assert hashlib.sha256(worker_bytes).hexdigest()==WORKER_SHA
worker=Path('/kaggle/temp/v23b-public-worker.py');worker.parent.mkdir(parents=True,exist_ok=True);worker.write_bytes(worker_bytes)
import importlib.util
s=importlib.util.spec_from_file_location('frozen_public_worker',worker);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
plans=[];stages=[]
for i,pin in enumerate(pins):
 packed=(source/f'p{i}-plan.zlib').read_bytes();assert hashlib.sha256(packed).hexdigest()==pin['packed_sha256']
 raw=zlib.decompress(packed);assert hashlib.sha256(raw).hexdigest()==pin['plan_sha256']
 plan=json.loads(raw);m.validate_plan(plan)
 stage=Path('/kaggle/temp')/plan['job'];stage.mkdir(parents=True,exist_ok=False)
 import base64
 for name,encoded in plan['files'].items():
  p=stage/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(base64.b64decode(encoded))
 plans.append(plan);stages.append(stage)
work=Path('/kaggle/working')
with (work/'install.log').open('x') as log:
 subprocess.run([sys.executable,'-m','pip','uninstall','-y','torchao','causal-conv1d'],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=120)
 subprocess.run([sys.executable,'-m','pip','install','--only-binary=:all:']+[k+'=='+v for k,v in plans[0]['packages'].items()],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=900)
sys.path[:0]=[str(stages[0]/'scripts'),str(stages[0]/'src')]
from v208_g1_eval_worker import locate_training,stage_asr
from v208_public import require_reference
from v20_model_download import download_model
from transformers import AutoTokenizer
base=Path('/kaggle/temp/v23b-c1178-base')
download_model(plans[0]['model'],base,min(started+13100,time.monotonic()+900))
assert hashlib.sha256(AutoTokenizer.from_pretrained(base,local_files_only=True).chat_template.encode()).hexdigest()==json.loads((stages[0]/'reference.json').read_text())['template_sha256']
runs=[];logs=[]
try:
 for i,(stage,plan) in enumerate(zip(stages,plans)):
  ref=json.loads((stage/'reference.json').read_text());spec=require_reference(ref,stage/'spec.json',stage)
  assert plan['packages']==ref['packages'] and plan['model']==ref['model']
  m.stage_public_input('/kaggle/input',stage/'public-input',plan)
  manifest_raw=(source/f'p{i}-manifest.json').read_bytes()
  assert hashlib.sha256(manifest_raw).hexdigest()==pins[i]['manifest_sha256']
  original_manifest=json.loads((stage/'public-input/manifest.json').read_text());manifest=json.loads(manifest_raw)
  assert {k:v for k,v in original_manifest.items() if k not in {'reference_sha256','spec_sha256'}}=={k:v for k,v in manifest.items() if k not in {'reference_sha256','spec_sha256'}}
  (stage/'public-input/manifest.json').write_bytes(manifest_raw)

  training=locate_training('/kaggle/input',spec,flat_destination=stage/'retained-training')
  asr=stage_asr('/kaggle/input',stage/'asr',spec['asr_sha256'])
  dest=work/f'p{i}';dest.mkdir()
  command=[sys.executable,str(stage/'scripts/v208_public.py'),'run']
  for key,value in {'bundle':stage/'public-input','reference':stage/'reference.json','spec':stage/'spec.json','repo':stage,'training':training,'base':base,'asr':asr,'output':dest/'public.jsonl'}.items():
   command.extend(['--'+key,str(value)])
  env=dict(os.environ,CUDA_VISIBLE_DEVICES=str(i),PYTHONPATH=str(stage/'scripts')+os.pathsep+str(stage/'src'),HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',TOKENIZERS_PARALLELISM='false',PYTHONDONTWRITEBYTECODE='1')
  log=(dest/'public.log').open('x');logs.append(log)
  runs.append(subprocess.Popen(command,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True))
  (dest/'input-provenance.json').write_text(json.dumps({'job':plan['job'],'source_pins':{k:v for k,v in plan['pins'].items() if k.startswith(('scripts/','src/'))},'gpu':i,'same_llm_and_inference_as_45_98':True,'asr_name':'W-PM','asr_epoch':EPOCH_LITERAL}))
 for process in runs:
  code=process.wait(timeout=max(1,14300-(time.monotonic()-started)))
  assert code==0,'Public shard failed; preserve partial evidence'
finally:
 for process in runs:
  if process.poll() is None:os.killpg(process.pid,signal.SIGTERM);process.wait()
 for log in logs:log.close()
(work/'wall-result.json').write_text(json.dumps({'exit_code':0,'seconds':time.monotonic()-started,'physical_gpu_hour_cap':8}))
"""
code=code.replace('PINS_LITERAL',repr(evidence['shards'])).replace('WORKER_SHA',repr(evidence['source_worker_sha256']))
code=code.replace('EPOCH_LITERAL',str(record['epoch']))
compile(code,'dual-public-orchestrator','exec')
nb={'nbformat':4,'nbformat_minor':5,'metadata':{'kernelspec':{'name':'python3','language':'python','display_name':'Python 3'}},'cells':[{'cell_type':'code','execution_count':None,'metadata':{},'outputs':[],'source':code.splitlines(True)}]}
kernel=job/'kernel';kernel.mkdir(exist_ok=True);atomic_json(kernel/'notebook.ipynb',nb)
evidence['notebook_sha256']=sha(kernel/'notebook.ipynb')
evidence['passed']=True
atomic_json(job/'cpu-preflight.json',evidence)
print(json.dumps({'job':JOB,'cpu_preflight':'PASS','same_inference_code_files':len(source_pins),'params_total':record['parameters_conservative']+4411424256}))
