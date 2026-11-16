import concurrent.futures
import json
import os
import subprocess
from datetime import datetime
from pathlib import Path
from autopilot_state import atomic_write,now,update_state
from check_training_jobs import parse_status

CLI=str(Path('~/.kaggle-venv/bin/kaggle').expanduser())
accounts=json.loads(Path('kaggle/accounts.local.json').read_text())
root=Path('outputs/kaggle')/('v72-b-user-audit-'+datetime.now().strftime('%H%M%S'))
root.mkdir()
claims=json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims']
def scan(account):
 env=dict(os.environ,KAGGLE_API_TOKEN=(Path(accounts[account]).expanduser()/'access_token').read_text().strip())
 def call(args,name):
  r=subprocess.run([CLI,*args],env=env,capture_output=True,text=True,timeout=55)
  (root/f'{account}-{name}.local.log').write_text(r.stdout+r.stderr)
  return r
 r=call(['kernels','list','--mine','--page-size','200','--sort-by','dateRun','--format','json'],'kernels')
 out={'account':account,'checked_at':now(),'list_ok':r.returncode==0,'jobs':[]}
 if r.returncode:return out
 try:items=json.loads(r.stdout)
 except ValueError:
  if r.stdout.strip()!='Not found':raise
  items=[]
 q=call(['quota','--format','json'],'quota')
 if q.returncode==0:
  quota=next(x for x in json.loads(q.stdout) if x['resource']=='GPU')
  out['gpu_hours_remaining']=float(quota['remaining'].removesuffix('h'))
 known={c['kernel_slug'] for c in claims if c['account']==account and c['status'] in ('claimed','running') and c.get('kernel_slug')}
 selected=[item for i,item in enumerate(items) if i<3 or item['ref'] in known or any(x in item['ref'].split('/')[-1] for x in ['pub-asr2','submission','public'])]
 for i,item in enumerate(selected):
  response=call(['kernels','status',item['ref']],f'status-{i}')
  try:status=parse_status(response.stdout) if response.returncode==0 else 'QUERY-ERROR'
  except ValueError:status='UNKNOWN'
  out['jobs'].append({'slug':item['ref'].split('/')[-1],'status':status,'last_run_utc':item.get('lastRunTime'),'checked_at':now()})
 out['total_kernels_listed']=len(items)
 return out
with concurrent.futures.ThreadPoolExecutor(max_workers=7) as pool:
 results=list(pool.map(scan,accounts))
atomic_write(root/'summary.json',{'checked_at':now(),'accounts':results})
for out in results:print(json.dumps(out,ensure_ascii=False),flush=True)
print('Summary '+str(root/'summary.json'),flush=True)
def update(s):
 for result in results:
  for observed in result['jobs']:
   for j in s['kaggle_jobs']:
    if j.get('account')==result['account'] and j.get('slug')==observed['slug'] and observed['status'] not in ('QUERY-ERROR','UNKNOWN'):
     from datetime import timedelta
     t=observed['checked_at']
     j.update(status=observed['status'],last_status_at=t,last_confirmed_at=t,last_confirmed_status=observed['status'],next_status_after=(datetime.fromisoformat(t)+timedelta(minutes=15)).isoformat())
 s['last_user_requested_account_audit']={'path':str(root/'summary.json'),'checked_at':now(),'accounts':7}
 return s
update_state('outputs/train-state.json',update)
