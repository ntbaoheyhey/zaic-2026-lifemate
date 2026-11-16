"""Refresh only unlaunched Saturday evaluation ASR; retain training identity."""
import base64, copy, hashlib, json, os, shutil, sys
from datetime import datetime
from pathlib import Path
sys.path[:0]=['scripts','src']
from v22_continue import refresh_evaluation_asr
from v22_jobs import seal
from v22_assets import expand_assets
from lifemate.run_io import atomic_json
load=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
bus=Path('outputs/handoff/v22'); manifest=load(bus/'A7-inputs.json')
selected=load(bus/'B2A.json')['asr_for_eval']
assert selected['name']=='W-PM' and selected['epoch']==4
root=Path('work/v22/wpm-eval');root.mkdir(exist_ok=True)
record_path=root/'asr-for-eval.json'
if record_path.exists():assert load(record_path)['files_sha256']==selected['files_sha256']
else:atomic_json(record_path,selected)
assets=root/'shared-assets';assets.mkdir(exist_ok=True)
for directory in ('work/v22/wave1-crossfit/shared-assets','work/v22/wave1-batched/shared-assets','work/v22/wave1/shared-assets'):
 for p in Path(directory).glob('*.zlib'):
  dest=assets/p.name
  if not dest.exists():os.link(p,dest)
  else:assert sha(dest)==sha(p)
claims=load('outputs/handoff/kaggle-claims.json')['claims']; arms=['D1','D2','D5','D4i','F4-lr-half']
friday_pin=sha(bus/'A7-friday-inputs.json');reports=[]
backup=root/'before-refresh';backup.mkdir(exist_ok=True)
if not (backup/'A7-inputs.json').exists():atomic_json(backup/'A7-inputs.json',manifest)
for arm in arms:
 r=manifest['arms'][arm];folder=Path('kaggle/jobs')/r['job']
 assert not any(c['job']==r['job'] for c in claims)
 assert not (Path('outputs/kaggle')/r['job']/'launch/push-attempt.json').exists()
 old=load(folder/'plan.local.json');assert sha(folder/'plan.local.json')==r['control_sha256']
 assert old['config']['asr_name']=='ASR2'
 new=refresh_evaluation_asr(old,record_path,selected['metadata_path'],assets)
 assert new['init_spec']==old['init_spec']
 for k in ('arm','pool_pins','planned_updates','excluded_ancestry','pools'):
  assert new['config'][k]==old['config'][k]
 for name,pin in old['pins'].items():
  if name.startswith(('scripts/','src/','pools/')):assert new['pins'][name]==pin
 assert new['config']['evaluation_spec']['asr_sha256']==selected['files_sha256']
 assert new['hard_wall_seconds']==old['hard_wall_seconds']
 expand_assets(new,assets)
 stage=root/r['job'];assert not stage.exists()
 pre=seal(new,base64.b64decode(new['files']['scripts/v22_worker.py']),stage)
 cpu={**load(folder/'cpu-preflight.json'),**pre,'passed':True,'asr_name':selected['name'],'asr_kind':selected['kind'],'asr_source_record_sha256':sha(record_path),'training_recipe_pools_code_unchanged':True}
 atomic_json(stage/'cpu-preflight.json',cpu)
 for name in ('input/v22-plan.zlib','input/v22-worker.py','kernel/notebook.ipynb','plan.local.json','preflight.json','cpu-preflight.json'):
  dest=backup/r['job']/name;dest.parent.mkdir(parents=True,exist_ok=True)
  assert not dest.exists();shutil.copyfile(folder/name,dest);shutil.copyfile(stage/name,folder/name)
 r.update(control_sha256=pre['plan_sha256'],status='ASR_REFRESH_LOCAL',shared_assets=new['external_assets'],asr_record=str(record_path),asr_metadata=selected['metadata_path'],asr_shared_assets=str(assets))
 reports.append({'arm':arm,'job':r['job'],'account':r['account'],'asr':'W-PM','training_identity_unchanged':True,'plan_sha256':pre['plan_sha256']})
manifest['asr_eval_refresh']={'status':'CPU_PREPARED','time':datetime.now().astimezone().isoformat(),'arms':arms,'record':str(record_path),'shared_assets':str(assets),'receipt':'outputs/handoff/v22/A7-asr-refresh.json'}
atomic_json(bus/'A7-inputs.json',manifest)
assert sha(bus/'A7-friday-inputs.json')==friday_pin
atomic_json(bus/'A7-asr-refresh.json',{'status':'CPU_PASS','time':datetime.now().astimezone().isoformat(),'arms':reports,'running_friday_manifest_unchanged':True,'weights_downloaded':False,'gpu_jobs_launched':0})
print(json.dumps({'status':'CPU_PASS','arms':arms,'asr':'W-PM','gpu_jobs_launched':0}),flush=True)
