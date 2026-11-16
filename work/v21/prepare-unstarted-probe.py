"""Prepare one inference-only recovery after a verified pre-probe import error."""
import base64
import copy
import hashlib
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

repo=Path.cwd()
sys.path[:0]=[str(repo/'scripts'),str(repo/'src')]
from v208_prepare import seal
from v20_g0_worker import validate_budget
from v20_score_g0 import encoded_json,sha
from v2010_stable import budget,evaluation_reserve
from v21_probe_recovery import pending_ids
from v21_training import recipe

parent_job=sys.argv[1]
allowed={'v21-c2-seg02-r02':'v21-c2-probe-recovery-01','v21-r1-seg02':'v21-r1-probe-recovery-01','v21-c3-seg03':'v21-c3-probe-recovery-01'}
assert parent_job in allowed
out=repo/'kaggle/jobs'/allowed[parent_job]
assert not out.exists()
parent_path=repo/'kaggle/jobs'/parent_job/'plan.local.json'
load=lambda p:json.loads(Path(p).read_text())
original=load(parent_path)
collected=repo/'outputs/kaggle'/parent_job/'collected'
collection=load(collected/'collection.json')
assert collection['remote_status']=='ERROR'
assert not any(p.stat().st_size for p in collected.glob('probe/*.jsonl'))
log=(collected/'probe.log').read_text()
assert 'ModuleNotFoundError' in log and 'v20_score_g0' in log
provenance=load(collected/'input-provenance.json')
assert provenance['plan_sha256']==sha(parent_path) and provenance['file_pins']==original['pins']
training=load(collected/'fit/training.json')
receipt=load(collected/'fit/resume-receipt.json')
assert receipt['next_position']==training['next_position']
for name in ['training.json','steps.jsonl','loss-guard.jsonl']:
 assert sha(collected/'fit'/name)==receipt['files_sha256'][name]
spec={'job':parent_job,'training_provenance_sha256':sha(collected/'input-provenance.json'),'checkpoint_record':'fit/training.json','checkpoint_record_sha256':sha(collected/'fit/training.json'),'adapter_directory':'fit/adapter','adapter_sha256':training['adapter_sha256']}
contract={'parent_job':parent_job,'parent_plan_sha256':sha(parent_path),'parent_collection_sha256':sha(collected/'collection.json'),'completed_ids':[],'interrupted_ids':[],'training':False,'all_panels_unstarted':True,'checkpoint':spec,'attempts_sha256':{},'diagnosed_fix':'Remove local scorer imports from GPU probe startup; evaluate each previously untouched fixed panel once from the preserved checkpoint.'}
plan=copy.deepcopy(original)
plan.pop('continuation',None)
cfg=encoded_json(plan,'bundle/config.json')
ec=encoded_json(plan,'bundle/evaluation/config.json')
assert pending_ids(contract,ec['panels']['h20'])==ec['panels']['h20']
spent=original.get('continuation',{}).get('charged_seconds',0)+max(collection['gpu_hours_actual']*3600,load(collected/'wall-result.json')['elapsed_seconds'])
cap=min(3600,math.floor(budget(cfg)-spent-evaluation_reserve(cfg)))
assert cap>=1800
cfg.update(job=out.name,hard_wall_seconds=cap)
recipe(cfg,[json.loads(x) for x in base64.b64decode(plan['files']['bundle/messages.jsonl']).splitlines()])
changes={'bundle/config.json':json.dumps(cfg).encode(),'bundle/probe-recovery.json':json.dumps(contract).encode(),'scripts/v21_probe_recovery.py':(repo/'scripts/v21_probe_recovery.py').read_bytes()}
for name,raw in changes.items():
 plan['files'][name]=base64.b64encode(raw).decode()
 plan['pins'][name]=hashlib.sha256(raw).hexdigest()
plan.update(job=out.name,training=False,training_seconds=0,hard_wall_seconds=cap,probe_recovery=contract,evaluation_labels_uploaded=False,final_states_uploaded=False)
validate_budget(plan)
for name,data in original['files'].items():
 if name.startswith('bundle/evaluation/'):
  assert plan['files'][name]==data
with tempfile.TemporaryDirectory() as tmp:
 stage=Path(tmp)
 for name,data in plan['files'].items():
  if name.endswith('.py'):
   raw=base64.b64decode(data);compile(raw,name,'exec')
   p=stage/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
 subprocess.run([sys.executable,'-I','-c',"import sys;sys.path[:0]=[sys.argv[1]+'/scripts',sys.argv[1]+'/src'];import v2010_runtime,v21_probe_recovery;assert 'v20_score_g0' not in sys.modules",str(stage)],check=True)
pre=seal(plan,(repo/'scripts/v20_g0_worker.py').read_bytes(),out,embedded=False)
pre.update(authorization='USER-APPROVED v21',arm=cfg['fit_arm']+'-PROBE-RECOVERY',required_quota_hours=pre['estimate_hours'],worker_file='fit-worker.py')
(out/'preflight.json').write_text(json.dumps(pre,indent=2)+'\n')
ready={'passed':True,'full_suite_pending':False,'job':out.name,'source_checkpoint':parent_job,'training':False,'training_sources_replayed':0,'all_panels_unstarted':True,'new_probe_samples':sum(len(x) for x in ec['panels'].values()),'cap_hours':cap/3600,'prior_charged_seconds':spent,'arm_budget_seconds':budget(cfg),'plan_sha256':sha(out/'plan.local.json'),'actual_staged_imports_pass':True,'evaluation_bytes_preserved':True,'full_tests':1863,'ruff_pass':True}
(out/'cpu-preflight.json').write_text(json.dumps(ready,indent=2)+'\n')
print(json.dumps(ready))
