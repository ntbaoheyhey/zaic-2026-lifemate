"""Prepare the fixed-F5 comparison with a small overlay on existing private inputs."""
import argparse,ast,base64,hashlib,json,subprocess,sys,zlib
from pathlib import Path
from kaggle_common import BUS,atomic_json,load,sha
from v24_asr_public import delta,replace_asr

p=argparse.ArgumentParser()
p.add_argument('--candidate',type=Path,required=True)
p.add_argument('--job',default='v24b-f5-wpl-low-lr-public-01')
p.add_argument('--dry-run',action='store_true')
a=p.parse_args()
record=load(a.candidate)
assert record['name']=='W-PL' and record['parameters_conservative']==1543304960
if not a.dry_run:
 assert record['epoch']==6 and record['train_clips']==5036 and not record['public_audio_used_for_training']
 assert record['status']=='PUBLIC20_LANGUAGE_AND_TIMING_REVIEW_PENDING'
 assert sha(record['export_receipt'])==record['export_receipt_sha256']
job=Path('kaggle/jobs')/a.job
assert not (Path('outputs/kaggle')/a.job/'launch/push-attempt.json').exists()
baseline=Path('kaggle/jobs/v23b-f5-c1646-wpm-all-public-01')
basepre=load(baseline/'cpu-preflight.json')
assert basepre['notebook_sha256']==sha(baseline/'kernel/notebook.ipynb')
fix=load(BUS/'B2A.json')['oom_fixed']
assert fix['status']=='GPU_VALIDATED'
# The public comparison uses its frozen baseline below, not evolving release code.
# Each shard must still carry the exact GPU-validated memory-fix source hash.
metadata={n:(Path(record['metadata_path'])/n).read_bytes() for n in record['files_sha256'] if not n.endswith('.safetensors')}
overlays=[];pins=[]
worker=baseline/'input/public-worker.py'
assert sha(worker)==basepre['source_worker_sha256']
for i,oldpin in enumerate(basepre['shards']):
 packed=(baseline/f'input/p{i}-plan.zlib').read_bytes()
 assert hashlib.sha256(packed).hexdigest()==oldpin['packed_sha256']
 raw=zlib.decompress(packed);assert hashlib.sha256(raw).hexdigest()==oldpin['plan_sha256']
 old=json.loads(raw)
 assert old['pins']['scripts/v22_release_asr.py']==fix['code_sha256']
 plan=replace_asr(old,record,metadata,job=a.job+'-p'+str(i))
 overlay=delta(old,plan);overlays.append(overlay)
 serialized=json.dumps(plan,sort_keys=True,separators=(',',':')).encode()
 manifest=load(baseline/f'input/p{i}-manifest.json')
 manifest.update(reference_sha256=plan['pins']['reference.json'],spec_sha256=plan['pins']['spec.json'])
 manifest_raw=json.dumps(manifest,sort_keys=True,separators=(',',':')).encode()
 pin={'index':i,'plan_sha256':hashlib.sha256(serialized).hexdigest(),'manifest_sha256':hashlib.sha256(manifest_raw).hexdigest(),'samples':317}
 pins.append(pin)
 if not a.dry_run:
  stage=job/f'cpu-stage-{i}'
  for name,encoded in plan['files'].items():
   target=stage/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(base64.b64decode(encoded,validate=True))
  atomic_json(job/f'p{i}-plan.local.json',plan)
  check="import importlib.util,json,sys;from pathlib import Path;stage=Path(sys.argv[1]);sys.path[:0]=[str(stage/'scripts'),str(stage/'src')];s=importlib.util.spec_from_file_location('worker',sys.argv[2]);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);plan=json.loads(Path(sys.argv[3]).read_text());m.validate_plan(plan);from v208_public import require_reference;require_reference(json.loads((stage/'reference.json').read_text()),stage/'spec.json',stage);print('Frozen F5 source validation PASS')"
  subprocess.run([sys.executable,'-c',check,str(stage),str(worker),str(job/f'p{i}-plan.local.json')],check=True)
notebook=load(baseline/'kernel/notebook.ipynb')
code=''.join(notebook['cells'][0]['source'])
node=next(n for n in ast.parse(code).body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='pins' for t in n.targets))
lines=code.splitlines(True)
lines[node.lineno-1:node.end_lineno]=['pins='+repr(pins)+'\n','base_pins='+repr(basepre['shards'])+'\n','overlays='+repr(overlays)+'\n']
code=''.join(lines)
code=code.replace("==pins[0]['packed_sha256']", "==base_pins[0]['packed_sha256']")
old=" packed=(source/f'p{i}-plan.zlib').read_bytes();assert hashlib.sha256(packed).hexdigest()==pin['packed_sha256']\n raw=zlib.decompress(packed);assert hashlib.sha256(raw).hexdigest()==pin['plan_sha256']\n plan=json.loads(raw);m.validate_plan(plan)"
new=""" packed=(source/f'p{i}-plan.zlib').read_bytes();assert hashlib.sha256(packed).hexdigest()==base_pins[i]['packed_sha256']
 raw=zlib.decompress(packed);assert hashlib.sha256(raw).hexdigest()==base_pins[i]['plan_sha256']
 plan=json.loads(raw);m.validate_plan(plan)
 overlay=overlays[i]
 for section in ('files','pins'):
  plan[section].update(overlay[section])
  for name in overlay[section+'_removed']:del plan[section][name]
 plan['job']=overlay['job']
 assert hashlib.sha256(json.dumps(plan,sort_keys=True,separators=(',',':')).encode()).hexdigest()==pin['plan_sha256']
 m.validate_plan(plan)"""
assert code.count(old)==1;code=code.replace(old,new)
old="  manifest_raw=(source/f'p{i}-manifest.json').read_bytes()\n  assert hashlib.sha256(manifest_raw).hexdigest()==pins[i]['manifest_sha256']"
new="""  manifest_raw=(source/f'p{i}-manifest.json').read_bytes()
  assert hashlib.sha256(manifest_raw).hexdigest()==base_pins[i]['manifest_sha256']
  patched=json.loads(manifest_raw)
  patched.update(reference_sha256=plan['pins']['reference.json'],spec_sha256=plan['pins']['spec.json'])
  manifest_raw=json.dumps(patched,sort_keys=True,separators=(',',':')).encode()
  assert hashlib.sha256(manifest_raw).hexdigest()==pins[i]['manifest_sha256']"""
assert code.count(old)==1;code=code.replace(old,new)
old="'asr_name':'W-PM','asr_epoch':6"
assert code.count(old)==1;code=code.replace(old,"'asr_name':'W-PL','asr_epoch':6")
compile(code,a.job,'exec')
notebook['cells'][0]['source']=code.splitlines(True)
notebook['cells'][0]['id']='fixed-f5-low-lr-public'
raw=json.dumps(notebook,indent=2).encode();assert len(raw)<1_000_000
if a.dry_run:
 print(json.dumps({'status':'LOCAL_DRY_RUN_PASS','notebook_bytes':len(raw),'shards':len(pins),'candidate_epoch':record['epoch'],'source_files_changed':0,'remote_actions':0}));raise SystemExit
(job/'kernel').mkdir(parents=True,exist_ok=True);atomic_json(job/'kernel/notebook.ipynb',notebook)
pre={'job':a.job,'status':'CPU_PREPARED','same_llm':'F5-c1646 alpha1','baseline_public_job':basepre['job'],'baseline_input_dataset':load(baseline/'input/dataset-metadata.json')['id'],'asr_candidate':str(a.candidate),'candidate_sha256':sha(a.candidate),'asr_sha256':record['sha256'],'asr_epoch':6,'conservative_total':5954729216,'source_commit':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'memory_fix_commit':fix['commit'],'source_worker_sha256':sha(worker),'shards':pins,'notebook_sha256':sha(job/'kernel/notebook.ipynb'),'new_data_upload_required':False,'physical_gpu_hour_cap':8,'watchdog':50,'public_slot_rule':'empty<=50;user uploads','adoption_rule':'same-LLM public>=current BEST+0.3'}
atomic_json(job/'cpu-preflight.json',pre)
print(json.dumps({'status':'CPU_PREPARED','job':a.job,'notebook_bytes':len(raw),'new_data_upload_required':False}))
