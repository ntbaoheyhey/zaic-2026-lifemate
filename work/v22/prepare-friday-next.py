"""Prepare one remaining Friday arm after its C1 eval account is released."""
import argparse,base64,copy,datetime,json,math,os,sys
from pathlib import Path
sys.path.insert(0,'scripts')
from v22_jobs import seal
from v22_training import planned_updates,sha
parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('arm',choices=['F3','D3','F5','F4s']);args=parser.parse_args()
root=Path.cwd();bus=root/'outputs/handoff/v22';arm=args.arm;account={'F3':'acc12','D3':'acc14','F5':'acc13','F4s':'acc21'}[arm]
load=lambda p:json.loads(Path(p).read_text())
claims=load('outputs/handoff/kaggle-claims.json')['claims'];assert not any(c['account']==account and c['status'] in ['running','claimed','reserved','unavailable'] for c in claims)
friday=load(bus/'A7-friday-inputs.json');assert arm not in friday['arms']
for preceding in friday['order'][:friday['order'].index(arm)]:
 assert preceding in friday['arms'] and any(c['job']==friday['arms'][preceding]['job'] for c in claims)
folder=Path(load('kaggle/accounts.local.json')[account]).expanduser();os.environ['KAGGLE_CONFIG_DIR']=str(folder);os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
from kaggle.api.kaggle_api_extended import KaggleApi
api=KaggleApi();api.authenticate();quota=api.quota_view().gpu_quota
remaining=(quota.total_time_allowed-quota.time_used-quota.time_reserved).total_seconds()/3600
now=datetime.datetime.now().astimezone();deadline=datetime.datetime.fromisoformat(friday['finish_before'])
seconds=math.floor(min(11,remaining-.7,(deadline-now).total_seconds()/3600-.1)*3600)
assert seconds>0 and not quota.time_reserved.total_seconds()
prior=load(bus/'A7-inputs.json')['arms'][arm];old=root/'kaggle/jobs'/prior['job'];plan=load(old/'plan.local.json')
datasets=load(bus/'datasets.json')
job=f'v22a-{arm.lower()}-fri-seg01';output=root/'kaggle/jobs'/job;assert not output.exists()
plan['job']=job;plan['config']['job']=job;plan['hard_wall_seconds']=seconds;plan['config']['arm']['time_cap_hours']=22+seconds/3600
if arm=='D3':plan['config']['arm']['epochs']=3
pools={name:[json.loads(line) for line in (root/datasets['pools'][name]['training']).read_text().splitlines()] for name in plan['config']['arm']['datasets']}
for name in pools:assert sha(root/datasets['pools'][name]['training'])==plan['config']['pool_pins'][name]
schedule=copy.deepcopy(plan['config']['arm']);schedule['epochs']=3
old_updates=plan['config']['planned_updates'];plan['config']['planned_updates']=planned_updates(schedule,pools,set(plan['config']['excluded_ancestry']))
plan['friday_extra']={'authorization':'USER-APPROVED v22.3-A' if arm in {'F5','F4s'} else 'USER-APPROVED v22.1-A','extra_segment_hours':seconds/3600,'planned_segments':3,'original_planned_updates':old_updates,'schedule_epochs':3,'continue_after':'2026-11-14T07:05:00+07:00','same_account':account,'finish_before':friday['finish_before']}
checks=load(bus/'A7-checks.json')
for name,pin in checks['source_sha256'].items():assert plan['pins']['scripts/'+name]==pin
pre=seal(plan,base64.b64decode(plan['files']['scripts/v22_worker.py']),output)
cpu=load(old/'cpu-preflight.json');cpu.update(pre,passed=True,friday_extra=plan['friday_extra'],planned_updates=plan['config']['planned_updates'],no_training_code_changed=True,reference_checks='outputs/handoff/v22/A7-checks.json',live_quota={'time':now.isoformat(),'remaining_hours':remaining})
(output/'cpu-preflight.json').write_text(json.dumps(cpu,indent=2)+'\n')
record=copy.deepcopy(prior);record.update(job=job,account=account,status='LOCAL_FRIDAY_PREPARED',preflight=str(output.relative_to(root)/'cpu-preflight.json'),control_sha256=sha(output/'plan.local.json'),friday_extra=plan['friday_extra'],planned_updates=plan['config']['planned_updates'],original_saturday_job=prior['job'])
friday['arms'][arm]=record
(bus/'A7-friday-inputs.json').write_text(json.dumps(friday,indent=2)+'\n')
print(json.dumps({'arm':arm,'job':job,'account':account,'cap_hours':seconds/3600,'total_hours':22+seconds/3600,'planned_updates':plan['config']['planned_updates'],'remaining_quota':remaining}))
