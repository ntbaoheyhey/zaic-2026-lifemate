import base64,copy,datetime,hashlib,json,math,sys
from pathlib import Path
repo=Path.cwd();code=repo/'.worktrees/train';sys.path[:0]=[str(code/'scripts'),str(code/'src')]
from v208_prepare import seal
from v21_training import recipe
from v20_g0_worker import validate_budget
from v20_score_g0 import sha
from v2010_stable import budget,evaluation_reserve
load=lambda p:json.loads(Path(p).read_text())
summary=[]
for oldjob,newjob,arm in [('v21-c1-probe-recovery-02','v21-c1-probe-recovery-03','C1-PROBE-RECOVERY'),('v21-c2-seg02','v21-c2-seg02-r02','C2')]:
 out=repo/'kaggle/jobs'/newjob;assert not out.exists();old=repo/'kaggle/jobs'/oldjob/'plan.local.json';plan=copy.deepcopy(load(old));oldcol=repo/'outputs/kaggle'/oldjob/'collected';coll=load(oldcol/'collection.json');assert coll['remote_status']=='ERROR' and not (oldcol/'input-provenance.json').exists()
 cfg=json.loads(base64.b64decode(plan['files']['bundle/config.json']));cfg['job']=newjob;plan['job']=newjob
 if plan.get('probe_recovery'):
  failed=[{'plan':f'kaggle/jobs/v21-c1-probe-recovery-{i:02d}/plan.local.json','collected':f'outputs/kaggle/v21-c1-probe-recovery-{i:02d}/collected'} for i in (1,2)]
  plan['failed_recovery_evidence']=failed
 else:
  cost=max(coll['gpu_hours_actual']*3600,load(oldcol/'wall-result.json')['elapsed_seconds']);c=plan['continuation'];c['charged_seconds']+=cost;c['remaining_seconds']=max(0,math.floor(budget(cfg)-c['charged_seconds']));c['setup_failures']=[{'job':oldjob,'collection_sha256':sha(oldcol/'collection.json'),'wall_sha256':sha(oldcol/'wall-result.json'),'charged_seconds':cost,'new_sources':0}];assert c['next_position']==load(old)['continuation']['next_position'];assert cfg['hard_wall_seconds']+c['charged_seconds']<=budget(cfg)-evaluation_reserve(cfg)
 changes={'bundle/config.json':json.dumps(cfg).encode(),'scripts/v20_model_download.py':(code/'scripts/v20_model_download.py').read_bytes()}
 for name,data in changes.items():plan['files'][name]=base64.b64encode(data).decode();plan['pins'][name]=hashlib.sha256(data).hexdigest()
 validate_budget(plan);recipe(cfg,[json.loads(x) for x in base64.b64decode(plan['files']['bundle/messages.jsonl']).splitlines()])
 for name,data in plan['files'].items():
  if name.endswith('.py'):compile(base64.b64decode(data),name,'exec')
 pre=seal(plan,(code/'scripts/v20_g0_worker.py').read_bytes(),out,embedded=False);pre.update(authorization='USER-APPROVED v21',arm=arm,required_quota_hours=pre['estimate_hours'],worker_file='fit-worker.py');(out/'preflight.json').write_text(json.dumps(pre,indent=2)+'\n')
 ready={'passed':True,'job':newjob,'plan_sha256':pre['plan_sha256'],'diagnosed_retry_of':oldjob,'arm':arm,'training_sources_replayed':0,'cap_hours':pre['estimate_hours'],'bootstrap_budget_validated':True,'full_suite_pending':True}
 if plan.get('probe_recovery'):ready.update(new_probe_samples=16,preserved_completed=3,preserved_failed=1,failed_recovery_evidence=failed)
 else:ready.update(next_position=plan['continuation']['next_position'],charged_seconds=plan['continuation']['charged_seconds'],remaining_seconds=plan['continuation']['remaining_seconds'])
 (out/'cpu-preflight.json').write_text(json.dumps(ready,indent=2)+'\n');summary.append(ready)
Path('work/v21/recovery-retries-readiness.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary))
