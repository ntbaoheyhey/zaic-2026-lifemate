import concurrent.futures
import hashlib
import json
import os
import subprocess
from datetime import datetime,timedelta,timezone
from pathlib import Path
from autopilot_state import now,atomic_write,update_state
from check_training_jobs import parse_status
from kaggle_claims import edit_claims,eligible_accounts
from kaggle_preflight import preflight

JOB='v7-b-llm-common-fast48-01'
ROOT=Path('outputs/kaggle')/JOB
CLI=str(Path('~/.kaggle-venv/bin/kaggle').expanduser())
ACCOUNTS=json.loads(Path('kaggle/accounts.local.json').read_text())
REPORT=ROOT/('claim-audit-'+datetime.now().strftime('%H%M%S'))
REPORT.mkdir()
def call(account,args,label,timeout=55):
 env=dict(os.environ,KAGGLE_API_TOKEN=(Path(ACCOUNTS[account]).expanduser()/'access_token').read_text().strip())
 r=subprocess.run([CLI,*args],env=env,capture_output=True,text=True,timeout=timeout)
 (REPORT/(account+'-'+label+'.local.log')).write_text(r.stdout+r.stderr)
 return r
def observe(account):
 r=call(account,['kernels','list','--mine','--page-size','200','--sort-by','dateRun','--format','json'],'inventory')
 if r.returncode:return account,{'inventory_idle':False}
 try:items=json.loads(r.stdout)
 except ValueError:return account,{'inventory_idle':False}
 status=[]
 cutoff=datetime.now(timezone.utc)-timedelta(hours=13)
 for i,item in enumerate(items):
  stamp=item.get('lastRunTime')
  if not stamp:return account,{'inventory_idle':False}
  if datetime.fromisoformat(stamp).replace(tzinfo=timezone.utc)<cutoff:continue
  state=json.loads(Path('outputs/train-state.json').read_text())
  cached=[j for j in state['kaggle_jobs'] if j.get('account')==account and j.get('slug')==item['ref'].split('/')[-1] and j.get('last_confirmed_at')]
  if cached and datetime.fromisoformat(stamp).replace(tzinfo=timezone.utc)<=datetime.fromisoformat(cached[0]['last_confirmed_at']) and datetime.now(timezone.utc)-datetime.fromisoformat(cached[0]['last_confirmed_at'])<timedelta(minutes=15):
   status.append(cached[0]['last_confirmed_status'])
  else:
   r=call(account,['kernels','status',item['ref']],f'status-{i}')
   if r.returncode:return account,{'inventory_idle':False}
   status.append(parse_status(r.stdout))
 r=call(account,['quota','--format','json'],'quota')
 if r.returncode:return account,{'inventory_idle':False}
 quota=next(x for x in json.loads(r.stdout) if x['resource']=='GPU')
 s=json.loads(Path('outputs/train-state.json').read_text())
 gpu_verified=account in {f'acc{i}' for i in range(1,6)} or s.get('account_onboarding',{}).get('results',{}).get(account,{}).get('gpu',{}).get('status')=='PASS'
 return account,dict(inventory_idle=all(v in ('COMPLETE','ERROR','CANCEL_ACKNOWLEDGED','CANCELLED') for v in status),gpu_verified=gpu_verified,gpu_hours_remaining=float(quota['remaining'].removesuffix('h')),owner=items[0]['ref'].split('/')[0],checked_at=now())

assert json.loads(Path('outputs/train-state.json').read_text()).get('user_paused') is False
kernel=ROOT/'kernel'
report=preflight(kernel/'notebook.ipynb',ROOT/'upload')
assert report['notebook_sha256']=='3b5516024e39afc7d5c9771487e493ee71dd706858a2e3027e1d35ecc3d88f63'
atomic_write(REPORT/'preflight.json',report)
with edit_claims() as doc:
 active=[c for c in doc['claims'] if c['session']=='B' and c['status'] in ('claimed','running')]
 assert len({c['account'] for c in active})<3
 assert not any(c['job']==JOB and c['status'] in ('claimed','running','done') for c in doc['claims']), 'Never submit a duplicate'
 blocked={c['account'] for c in doc['claims'] if c['status'] in ('claimed','running','unavailable')}
 candidates=sorted(set(ACCOUNTS)-blocked)
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
  observations=dict(pool.map(observe,candidates))
 eligible=eligible_accounts(doc,'B',{a:4200/3600 for a in candidates},observations)
 assert eligible, 'No eligible account; keep waiting'
 account=eligible[0];evidence=observations[account];owner=evidence['owner'];stamp=now()
 doc['claims'].append(dict(account=account,session='B',job=JOB,kernel_slug='',status='claimed',claimed_at=stamp,expected_end=(datetime.fromisoformat(stamp)+timedelta(minutes=90)).isoformat(),gpu_hours_estimate=4200/3600,gpu_hours_before=evidence['gpu_hours_remaining'],note='Common heldout fast48 after verified smoke; highest remaining eligible quota, reserve 3h; private portable input.'))
safe={a:{k:v for k,v in e.items() if k!='owner'} for a,e in observations.items()}
atomic_write(REPORT/'selection.json',{'selected':account,'observations':safe})
for source,target in [
 (Path('kaggle/jobs')/JOB/'kernel-metadata.json',kernel/'kernel-metadata.json'),
 (Path('kaggle/jobs')/JOB/'dataset-metadata.json',ROOT/'upload/dataset-metadata.json')]:
 metadata=json.loads(source.read_text().replace('<KAGGLE_OWNER>',owner))
 if source.name=='kernel-metadata.json':assert metadata['is_private'] is True and not metadata['kernel_sources']
 atomic_write(target,metadata)
metadata=json.loads((kernel/'kernel-metadata.json').read_text())
print(json.dumps({'selected_account':account,'gpu_hours_remaining':evidence['gpu_hours_remaining'],'claim_at':stamp}),flush=True)
def fail(reason):
 with edit_claims() as doc:
  c=next(c for c in doc['claims'] if c['job']==JOB and c['session']=='B' and c['account']==account and c['claimed_at']==stamp)
  c.update(status='failed',note=reason,finished_at=now())
 raise SystemExit(reason)
assert json.loads(Path('outputs/train-state.json').read_text()).get('user_paused') is False
r=call(account,['datasets','list','--mine','--page-size','100','--format','json'],'datasets-before')
if r.returncode:raise SystemExit('Dataset inventory failed; claim retained for reconciliation.')
try:datasets=json.loads(r.stdout)
except ValueError:
 assert r.stdout.strip() in ('No datasets found','No datasets found.','Not found')
 datasets=[]
exists=any(d['ref']==owner+'/lifemate-'+JOB for d in datasets)
print(json.dumps({'account':account,'dataset_already_exists':exists}),flush=True)
if not exists:
 r=call(account,['datasets','create','-p',str(ROOT/'upload'),'-r','skip'],'dataset-create',timeout=900)
 if r.returncode:fail('Private dataset create failed; no notebook push performed.')
r=call(account,['datasets','status',owner+'/lifemate-'+JOB],'dataset-status')
if r.returncode or 'ready' not in r.stdout.lower():raise SystemExit('Dataset not yet READY; claim retained, notebook not pushed. Resume this stage without recreating dataset.')
assert json.loads(Path('outputs/train-state.json').read_text()).get('user_paused') is False
r=call(account,['kernels','push','-p',str(kernel),'--accelerator','NvidiaTeslaT4','-t','4200'],'kernel-push')
if r.returncode or 'successfully pushed' not in r.stdout.lower():fail('Notebook push returned an error; reconcile exact slug before any retry.')
submitted=now()
with edit_claims() as doc:
 c=next(c for c in doc['claims'] if c['job']==JOB and c['session']=='B' and c['account']==account and c['claimed_at']==stamp)
 c.update(status='running',kernel_slug=metadata['id'],pushed_at=submitted)
def update(s):
 j=next(j for j in s['kaggle_jobs'] if j['id']==JOB)
 j.pop('pause_reason',None)
 j.update(account=account,slug=metadata['id'].split('/')[-1],status='RUNNING',dataset_upload_status='READY',claim_status='running',submitted_at=submitted,next_status_after=(datetime.fromisoformat(submitted)+timedelta(minutes=15)).isoformat(),gpu_hours_before=evidence['gpu_hours_remaining'],claim_audit=str(REPORT/'selection.json'),preflight=str(REPORT/'preflight.json'))
 return s
update_state('outputs/train-state.json',update)
print(json.dumps({'job':JOB,'account':account,'status':'RUNNING','gpu_hours_before':evidence['gpu_hours_remaining'],'private':True,'preflight_layouts':4}),flush=True)
