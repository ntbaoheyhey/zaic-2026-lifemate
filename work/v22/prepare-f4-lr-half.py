import base64,copy,json,sys
from pathlib import Path
from datetime import datetime
sys.path[:0]=['scripts','src']
from v22_jobs import seal
from v22_assets import expand_assets
from v22_training import planned_updates,epoch_rows,sha
load=lambda p:json.loads(Path(p).read_text())
bus=Path('outputs/handoff/v22');manifest=load(bus/'A7-inputs.json');arm='F4-lr-half';assert arm not in manifest['arms']
prior=manifest['arms']['F4s'];plan=copy.deepcopy(load(Path('kaggle/jobs')/prior['job']/'plan.local.json'))
recipe=load('.worktrees/train/configs/v22-arms.json')[arm];assert recipe['learning_rate']==1.25e-5 and recipe['seed']==2026 and recipe['init']=='C2-best'
plan['job']='v22a-f4-lr-half-seg01';plan['config'].update(job=plan['job'],arm_name=arm,arm=recipe)
expanded=expand_assets(plan,Path(manifest['shared_assets']));pools={name:[json.loads(l) for l in base64.b64decode(expanded['files']['pools/'+name+'.jsonl']).splitlines()] for name in recipe['datasets']}
plan['config']['planned_updates']=planned_updates(recipe,pools,set(plan['config']['excluded_ancestry']))
rows=epoch_rows(recipe,pools,0,set(plan['config']['excluded_ancestry']))
output=Path('kaggle/jobs')/plan['job'];pre=seal(plan,base64.b64decode(plan['files']['scripts/v22_worker.py']),output)
cpu=load(Path('kaggle/jobs')/manifest['arms']['F5']['job']/'cpu-preflight.json');cpu.update(pre,passed=True,training_rows_per_epoch=len(rows),extra_arm_authorization='USER-APPROVED v22.3-A',same_frozen_training_code=True)
(output/'cpu-preflight.json').write_text(json.dumps(cpu,indent=2)+'\n')
record=copy.deepcopy(prior);record.update(job=plan['job'],account='acc7',status='LOCAL_EXTRA_PREPARED',preflight=str(output/'cpu-preflight.json'),control_sha256=sha(output/'plan.local.json'),planned_updates=plan['config']['planned_updates'],extra_arm_authorization='USER-APPROVED v22.3-A',conditional_on_spare_account_after_primary_batch=True)
record.pop('kernel_sources',None);manifest['arms'][arm]=record;manifest['v22_3']={'Friday_resume_arms':['F4','D4','F3','D3','F5','F4s'],'fresh_arms':['D1','D2','D5','D4i'],'extra_arms':[arm],'keep_eval_pool_accounts':2,'B_accounts_after_reset':3}
for name in ['F5','F4s']:
 r=manifest['arms'][name];r.update(original_saturday_account=r['account'],account={'F5':'acc13','F4s':'acc21'}[name],friday_manifest='outputs/handoff/v22/A7-friday-inputs.json',saturday_rule='Exact continuation of Friday segment only; never launch original fresh segment',status='FRIDAY_RUNNING_EXACT_RESUME_REQUIRED')
manifest['launch_order']=['F4','D4','F3','D3','F5','F4s','D1','D2','D5','D4i',arm];manifest['updated_at']=datetime.now().astimezone().isoformat();(bus/'A7-inputs.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({'arm':arm,'status':'CPU_PREPARED','account':'acc7','planned_updates':plan['config']['planned_updates'],'rows_per_epoch':len(rows),'learning_rate':recipe['learning_rate'],'init':plan['init_spec']['job'],'gpu_jobs_launched':0}))
