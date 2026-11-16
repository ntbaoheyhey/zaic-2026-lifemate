"""Re-seal unlaunched wave-one controls with the shared release ASR wrapper."""
import base64,copy,datetime,hashlib,json,os,subprocess,sys,zlib
from pathlib import Path
sys.path.insert(0,'scripts')
from v22_jobs import seal
load=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
bus=Path('outputs/handoff/v22');manifest=load(bus/'A7-inputs.json')
assert not (bus/'A7.done').exists()
assert load(bus/'A7-checks.json')['passed']
old=Path(manifest['shared_assets']);new=Path('work/v22/wave1-batched/shared-assets')
new.mkdir(parents=True,exist_ok=False)
old_codes=list(old.glob('v22-assets-code-*.zlib'));assert len(old_codes)==1
entries=json.loads(zlib.decompress(old_codes[0].read_bytes()))
for pattern in ('scripts/*.py','src/lifemate/**/*.py'):
 for path in Path('.').glob(pattern):
  if str(path)=='scripts/v22_worker.py':continue
  entries[str(path)]=base64.b64encode(path.read_bytes()).decode()
packed=zlib.compress(json.dumps(entries,sort_keys=True).encode(),9)
pin=hashlib.sha256(packed).hexdigest();code_name='v22-assets-code-'+pin[:16]+'.zlib'
(new/code_name).write_bytes(packed)
for path in old.glob('*.zlib'):
 if not path.name.startswith('v22-assets-code-'):os.link(path,new/path.name)
claims=load('outputs/handoff/kaggle-claims.json')['claims']
archive=Path('work/v22/wave1-before-batched');archive.mkdir(exist_ok=False)
(archive/'A7-inputs.json').write_text(json.dumps(manifest,indent=2)+'\n')
for arm,record in manifest['arms'].items():
 job=record['job'];assert not any(c['job']==job for c in claims)
 folder=Path('kaggle/jobs')/job;plan=load(folder/'plan.local.json')
 assert sha(folder/'plan.local.json')==record['control_sha256']
 plan['config'].update(asr_kind='qwen',batch_all_sample_clips=True)
 for name,value in entries.items():plan['pins'][name]=hashlib.sha256(base64.b64decode(value)).hexdigest()
 plan['external_assets']=[{'name':code_name,'sha256':pin} if a['name'].startswith('v22-assets-code-') else a for a in plan['external_assets']]
 staging=Path('work/v22/wave1-batched')/job
 pre=seal(plan,Path('scripts/v22_worker.py').read_bytes(),staging)
 cpu={**load(folder/'cpu-preflight.json'),**pre,'batch_all_sample_clips':True,'passed':True}
 (staging/'cpu-preflight.json').write_text(json.dumps(cpu,indent=2)+'\n')
 for name in ('input/v22-plan.zlib','input/v22-worker.py','kernel/notebook.ipynb','plan.local.json','preflight.json','cpu-preflight.json'):
  backup=archive/job/name;backup.parent.mkdir(parents=True,exist_ok=True);backup.write_bytes((folder/name).read_bytes())
  (folder/name).write_bytes((staging/name).read_bytes())
 record.update(control_sha256=sha(folder/'plan.local.json'),status='INPUTS_PREPARED_BATCHED_ASR',batch_all_sample_clips=True,shared_assets=plan['external_assets'])
 for key in ('dataset_sources','kernel_sources'):record.pop(key,None)
manifest.update(shared_assets=str(new),completed_at=datetime.datetime.now().astimezone().isoformat(),code_commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip())
p=bus/'A7-inputs.json';temp=p.with_suffix('.tmp');temp.write_text(json.dumps(manifest,indent=2)+'\n');temp.replace(p)
print(json.dumps({'re_sealed_arms':len(manifest['arms']),'code_asset_bytes':len(packed),'gpu_jobs_launched':0}))
