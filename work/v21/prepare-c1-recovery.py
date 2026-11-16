import base64,copy,hashlib,json,sys
from pathlib import Path
repo=Path.cwd();code=repo/'.worktrees/train';sys.path[:0]=[str(code/'scripts'),str(code/'src')]
from v208_prepare import seal
from v21_training import recipe
from v21_probe_recovery import pending_ids,unresolved_outcome
from v20_score_g0 import sha
load=lambda p:json.loads(Path(p).read_text())
job='v21-c1-seg01-r02';out=repo/'kaggle/jobs/v21-c1-probe-recovery-01';assert not out.exists()
parent_path=repo/'kaggle/jobs'/job/'plan.local.json';parent=load(parent_path);collected=repo/'outputs/kaggle'/job/'collected';attempts=collected.parent/'recovery-evidence'
provenance=load(collected/'input-provenance.json');training=load(collected/'fit/training.json');assert provenance['plan_sha256']==sha(parent_path)
completed=[json.loads(x)['id'] for x in (collected/'probe/h20.jsonl').read_text().splitlines()]
assert completed==[json.loads(x)['id'] for x in (collected/'probe/h20.traces.jsonl').read_text().splitlines()]
failed=attempts/f'probe/h20-attempts/{len(completed):06d}'
assert not (failed/'outcome.json').exists() and not (failed/'result.json').exists()
sid=load(failed/'input.json')['id'];unresolved_outcome(sid,load(failed/'progress.json'))
spec={'job':job,'training_provenance_sha256':sha(collected/'input-provenance.json'),'checkpoint_record':'fit/training.json','checkpoint_record_sha256':sha(collected/'fit/training.json'),'adapter_directory':'fit/adapter','adapter_sha256':training['adapter_sha256']}
contract={'parent_job':job,'parent_plan_sha256':sha(parent_path),'parent_collection_sha256':sha(collected/'collection.json'),'completed_ids':completed,'interrupted_ids':[sid],'training':False,'checkpoint':spec,'attempts_sha256':{str(p.relative_to(attempts)):sha(p) for p in sorted((attempts/'probe/h20-attempts').rglob('*.json'))},'diagnosed_fix':'Keep SIGKILL at30seconds;allow bounded OS process reaping before the next sample;never replay any attempted source.'}
cfg=json.loads(base64.b64decode(parent['files']['bundle/config.json']));ec=json.loads(base64.b64decode(parent['files']['bundle/evaluation/config.json']))
pending=pending_ids(contract,ec['panels']['h20']);assert len(pending)==16
plan=copy.deepcopy(parent);plan.pop('continuation',None)
cfg.update(job=out.name,hard_wall_seconds=3600)
rows=[json.loads(x) for x in base64.b64decode(plan['files']['bundle/messages.jsonl']).splitlines()];recipe(cfg,rows)
changes={'bundle/config.json':json.dumps(cfg).encode(),'bundle/probe-recovery.json':json.dumps(contract).encode()}
for name in ['scripts/v2010_runtime.py','scripts/v21_probe_recovery.py']:
 changes[name]=(code/name).read_bytes()
for name,value in changes.items():
 plan['files'][name]=base64.b64encode(value).decode();plan['pins'][name]=hashlib.sha256(value).hexdigest()
plan.update(job=out.name,training=False,training_seconds=0,hard_wall_seconds=3600,probe_recovery=contract,evaluation_labels_uploaded=False,final_states_uploaded=False)
for name,value in plan['files'].items():
 if name.endswith('.py'):compile(base64.b64decode(value),name,'exec')
r=seal(plan,(code/'scripts/v20_g0_worker.py').read_bytes(),out,embedded=False)
r.update(authorization='USER-APPROVED v21',arm='C1-PROBE-RECOVERY',required_quota_hours=1.0,worker_file='fit-worker.py');(out/'preflight.json').write_text(json.dumps(r,indent=2)+'\n')
ready={'passed':True,'job':out.name,'training':False,'preserved_completed':3,'preserved_failed':1,'new_samples':16,'plan_sha256':r['plan_sha256'],'source_checkpoint':job,'cap_hours':1,'cumulative_arm_cap_hours':8,'evaluation_labels_uploaded':False,'final_states_uploaded':False,'inference_deadline':30,'os_reap_grace':30}
(out/'cpu-preflight.json').write_text(json.dumps(ready,indent=2)+'\n');Path('work/v21/c1-recovery.json').write_text(json.dumps(ready,indent=2)+'\n');print(json.dumps(ready))
