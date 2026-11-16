import json,os,re,sys,subprocess
from pathlib import Path
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
sys.path.insert(0,'scripts')
from kaggle_claims import edit_claims
from autopilot_state import atomic_write
stamp=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
claims=json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims']
config=json.loads(Path('kaggle/accounts.local.json').read_text())
root=Path('outputs/v10-d'); results=[]
for c in claims:
 if c['status'] not in {'running','claimed'} or not (c['session']=='unknown' or c['job']=='v9-p-main-pair-a152-03'):continue
 if c.get('next_status_after') and stamp<datetime.fromisoformat(c['next_status_after']):continue
 cred=Path(config[c['account']]).expanduser()
 env=dict(os.environ,KAGGLE_CONFIG_DIR=str(cred),KAGGLE_API_TOKEN=(cred/'access_token').read_text().strip())
 r=subprocess.run([str(Path('~/.kaggle-venv/bin/kaggle').expanduser()),'kernels','status',c['kernel_slug']],env=env,capture_output=True,text=True,timeout=55)
 m=re.search(r'KernelWorkerStatus\.([A-Z_]+)',r.stdout)
 status=m[1] if m and r.returncode==0 else 'UNKNOWN'
 report=dict(job=c['job'],account=c['account'],checked_at=stamp.isoformat(timespec='seconds'),status=status,exit=r.returncode,stdout=r.stdout,stderr=r.stderr)
 atomic_write(root/(c['account']+'-status-'+stamp.strftime('%Y%m%dT%H%M%S')+'.json'),report)
 results.append(report)
 with edit_claims(handoff='research/lifemate/D-NOW.md') as d:
  item=next(x for x in d['claims'] if x['job']==c['job'])
  item.update(last_status_at=stamp.isoformat(timespec='seconds'),next_status_after=(stamp+timedelta(minutes=10)).isoformat(timespec='seconds'),last_remote_status=status,observed_by='D')
  if status in {'COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED'}:item.update(status='done' if status=='COMPLETE' else 'failed',completed_at=stamp.isoformat(timespec='seconds'))
 print(json.dumps({k:report[k] for k in ['job','account','status','checked_at']}),flush=True)
if results: atomic_write(root/'status-latest.json',results)
