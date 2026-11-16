import hashlib
import importlib.util
import json
from datetime import datetime,timedelta
from pathlib import Path
from autopilot_state import now,update_state
from kaggle_claims import edit_claims

JOB='v7-b-main-resume-01'
root=Path('outputs/kaggle')/JOB
spec=importlib.util.spec_from_file_location('cli_local',Path('outputs/kaggle/v72-b-onboard.local.py'))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
s=json.loads(Path('outputs/train-state.json').read_text())
assert s['user_paused'] is False
assert next(j for j in s['kaggle_jobs'] if j['id']==JOB)['status']=='PREPARED-NOT-PUSHED'
with edit_claims() as d:
 claims=[c for c in d['claims'] if c['job']==JOB and c['session']=='B' and c['status'] in ('claimed','running')]
 assert len(claims)==1 and claims[0]['status']=='claimed'
 claim=claims[0].copy()
account=claim['account'];stamp=claim['claimed_at']
meta=json.loads((root/'kernel/kernel-metadata.json').read_text())
assert meta['is_private'] is True
notebook_hash=hashlib.sha256((root/'kernel/notebook.ipynb').read_bytes()).hexdigest()
assert notebook_hash=='c2d3d2eeb9815fc8c7c3a496993ae820f5816ff2239934e7bdf6c6973cc4336f'
dataset=json.loads((root/'upload/dataset-metadata.json').read_text())['id']
r=m.cli(account,['datasets','status',dataset,'--format','json'],root/'dataset-ready-check.local.json')
assert r.returncode==0,'Dataset status failed; retain claim and inspect'
status=json.loads(r.stdout)
assert str(status['status']).lower()=='ready','Dataset still processing; no push'
assert json.loads(Path('outputs/train-state.json').read_text())['user_paused'] is False
r=m.cli(account,['kernels','push','-p',str(root/'kernel'),'--accelerator','NvidiaTeslaT4','-t','25200'],root/'kernel-push.local.log')
assert r.returncode==0 and 'successfully pushed' in r.stdout.lower(),'Push unclear: retain claim; reconcile exact slug before retry'
t=now()
with edit_claims() as d:
 c=next(c for c in d['claims'] if c['job']==JOB and c['session']=='B' and c['claimed_at']==stamp)
 assert c['status']=='claimed'
 c.update(status='running',kernel_slug=meta['id'],pushed_at=t,expected_end=(datetime.fromisoformat(t)+timedelta(hours=7)).isoformat())
def update(s):
 j=next(j for j in s['kaggle_jobs'] if j['id']==JOB)
 j.update(account=account,status='RUNNING',slug=meta['id'].split('/')[-1],dataset_upload_status='READY',claim_status='running',submitted_at=t,next_status_after=(datetime.fromisoformat(t)+timedelta(minutes=15)).isoformat(),gpu_hours_before=claim['gpu_hours_before'],notebook_sha256=notebook_hash)
 j.pop('pause_reason',None)
 s.setdefault('share_actions',[]).append({'account':account,'job':JOB,'kernel_url':'https://www.kaggle.com/code/'+meta['id'],'dataset_url':'https://www.kaggle.com/datasets/'+dataset,'action':'Open Share, add Zalo AI Challenge 2026 with view permission; keep private.','created_at':t})
 return s
update_state('outputs/train-state.json',update)
print(json.dumps({'account':account,'job':JOB,'status':'RUNNING','submitted_at':t,'gpu_budget_seconds':25200,'private':True}),flush=True)
