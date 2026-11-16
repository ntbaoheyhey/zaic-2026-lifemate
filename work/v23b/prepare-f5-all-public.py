"""Prepare B4 with A's current BEST LLM and the verified generic ASR memory fix."""
import base64,hashlib,json,subprocess,sys,zlib
from pathlib import Path
from kaggle_common import BUS,load,sha,atomic_json
JOB='v23b-f5-c1646-wpm-all-public-01'
job=Path('kaggle/jobs')/JOB
assert not (Path('outputs/kaggle')/JOB/'launch/push-attempt.json').exists()
b=load(BUS/'B2A.json');fix=b['oom_fixed']
assert fix['status']=='GPU_VALIDATED' and fix['parity_exact']==20
assert fix['code_sha256']==sha('scripts/v22_release_asr.py')
record=load(BUS/'v23b-asr-all-wpm-01-inference-candidate.json')
assert record['public_run_gate_pass'] and record['epoch']==6 and record['name']=='W-PM'
assert record['parameters_conservative']+4411424256<6000000000
folder=job/'input';folder.mkdir(parents=True,exist_ok=True)
parents=[Path('outputs/kaggle')/f'v23a-f5-seg1-c00001646-first-742ac441-p{i}-01'/'launch' for i in (0,1)]
worker=(parents[0]/'source-read/public-worker.py').read_bytes()
assert worker==(parents[1]/'source-read/public-worker.py').read_bytes()
assert hashlib.sha256(worker).hexdigest()==load(parents[0]/'cpu-preflight.json')['worker_sha256']
(folder/'public-worker.py').write_bytes(worker)
pre={'job':JOB,'authorization':'USER-APPROVED v23-B09:30','same_llm':'F5-c1646 alpha1','comparison':'F5+WPLall and BEST49.68 F5+WPM e4','source_worker_sha256':sha(folder/'public-worker.py'),'memory_fix_receipt':fix['receipt'],'memory_fix_commit':fix['commit'],'asr_candidate':str(BUS/'v23b-asr-all-wpm-01-inference-candidate.json'),'asr_sha256':record['sha256'],'asr_epoch':6,'shards':[]}
for i,parent in enumerate(parents):
 plan=load(parent/'plan.local.json');oldspec=json.loads(base64.b64decode(plan['files']['spec.json']))
 assert sha(parent/'plan.local.json')==load(parent/'cpu-preflight.json')['plan_sha256']
 assert plan['pins']['scripts/v22_release_asr.py']==load(Path('kaggle/jobs')/fix['job']/'cpu-preflight.json')['baseline_asr_source_sha256']
 spec={**oldspec,'asr_sha256':record['files_sha256']}
 assert spec['alpha']==1.0 and spec['adapter_directory']=='checkpoints/c00001646/adapter'
 assert spec['job']=='v22a-f5-fri-seg01-r02'
 codepins={k:v for k,v in plan['pins'].items() if k.startswith(('scripts/','src/'))}
 def put(name,raw):
  plan['files'][name]=base64.b64encode(raw).decode();plan['pins'][name]=hashlib.sha256(raw).hexdigest()
 put('scripts/v22_release_asr.py',Path('scripts/v22_release_asr.py').read_bytes())
 put('spec.json',(json.dumps(spec,indent=2)+'\n').encode())
 ref=json.loads(base64.b64decode(plan['files']['reference.json']))
 ref.update(asr_name='W-PM',spec_sha256=plan['pins']['spec.json'],fit_receipt=hashlib.sha256(json.dumps(spec,sort_keys=True).encode()).hexdigest())
 ref['source_sha256']['scripts/v22_release_asr.py']=plan['pins']['scripts/v22_release_asr.py']
 put('reference.json',(json.dumps(ref,indent=2)+'\n').encode())
 for name in list(plan['files']):
  if name.startswith('asr/'):
   del plan['files'][name];del plan['pins'][name]
 for name,pin in record['files_sha256'].items():
  if name.endswith('.safetensors'):continue
  p=Path(record['metadata_path'])/name;assert sha(p)==pin;put('asr/'+name,p.read_bytes())
 changed=[k for k,v in codepins.items() if plan['pins'][k]!=v]
 assert changed==['scripts/v22_release_asr.py'] or set(changed)=={'scripts/v22_release_asr.py'}
 assert {k:v for k,v in spec.items() if k!='asr_sha256'}=={k:v for k,v in oldspec.items() if k!='asr_sha256'}
 manifest_path=Path('work/v23b/f5-parent')/f'p{i}/public-input/manifest.json'
 assert sha(manifest_path)==plan['input_manifest_sha256']
 manifest=load(manifest_path)
 manifest.update(reference_sha256=plan['pins']['reference.json'],spec_sha256=plan['pins']['spec.json'])
 atomic_json(folder/f'p{i}-manifest.json',manifest)
 plan['job']=JOB+'-p'+str(i);raw=json.dumps(plan).encode();packed=zlib.compress(raw,9)
 (folder/f'p{i}-plan.zlib').write_bytes(packed);atomic_json(job/f'p{i}-plan.local.json',plan)
 stage=job/f'cpu-stage-{i}'
 for name,encoded in plan['files'].items():
  path=stage/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(base64.b64decode(encoded))
 verify="import importlib.util,json,sys;from pathlib import Path;stage=Path(sys.argv[1]);sys.path[:0]=[str(stage/'scripts'),str(stage/'src')];s=importlib.util.spec_from_file_location('worker',sys.argv[2]);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);plan=json.loads(Path(sys.argv[3]).read_text());m.validate_plan(plan);from v208_public import require_reference;require_reference(json.loads((stage/'reference.json').read_text()),stage/'spec.json',stage);print('F5 source validation PASS')"
 subprocess.run([sys.executable,'-c',verify,str(stage),str(folder/'public-worker.py'),str(job/f'p{i}-plan.local.json')],check=True)
 pre['shards'].append({'index':i,'plan_sha256':hashlib.sha256(raw).hexdigest(),'packed_sha256':hashlib.sha256(packed).hexdigest(),'manifest_sha256':sha(folder/f'p{i}-manifest.json'),'parent_plan_sha256':sha(parent/'plan.local.json'),'samples':317,'changed_code_files':changed})
# Reuse the already exercised dual-shard supervisor, changing only bound inputs.
old=load('kaggle/jobs/v23b-c1178-wpl-all-public-01/kernel/notebook.ipynb')
code=''.join(old['cells'][0]['source'])
import ast
module=ast.parse(code)
assign=next(n for n in module.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='pins' for t in n.targets))
lines=code.splitlines(True);lines[assign.lineno-1:assign.end_lineno]=['pins='+repr(pre['shards'])+'\n'];code=''.join(lines)
oldpre=load('kaggle/jobs/v23b-c1178-wpl-all-public-01/cpu-preflight.json')
code=code.replace(repr(oldpre['source_worker_sha256']),repr(pre['source_worker_sha256']))
old_identity="'same_llm_and_inference_as_45_98':True,'asr_name':'W-PM','asr_epoch':4"
assert code.count(old_identity)==1
code=code.replace(old_identity, "'same_llm_F5_c1646':True,'generic_memory_fix_validated':True,'asr_name':'W-PM','asr_epoch':6")
assert "'asr_epoch':6" in code and 'same_llm_and_inference_as_45_98' not in code
compile(code,JOB,'exec')
old['cells'][0]['source']=code.splitlines(True)
(job/'kernel').mkdir(exist_ok=True);atomic_json(job/'kernel/notebook.ipynb',old)
pre.update(notebook_sha256=sha(job/'kernel/notebook.ipynb'),passed=True,conservative_total=record['parameters_conservative']+4411424256)
atomic_json(job/'cpu-preflight.json',pre)
print(json.dumps({'job':JOB,'preflight':'PASS','llm':pre['same_llm'],'asr':'W-PM all5036 e6','source_change':'validated generic ASR memory management only'}))
