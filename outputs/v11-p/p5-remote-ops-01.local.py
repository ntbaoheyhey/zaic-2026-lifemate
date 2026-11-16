import json,os,subprocess,sys
from datetime import datetime,timedelta
from pathlib import Path
from autopilot_state import atomic_write,now,update_state
from kaggle_claims import edit_claims
from cuda_latency import digest
job=Path('outputs/kaggle')/sys.argv[1];run=json.loads((job/'run.json').read_text());account=run['account'];action=sys.argv[2]
assert action in {'dataset','ready','push'}
assert not json.loads(Path('outputs/autopilot-state.json').read_text())['user_paused']
claims=json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims'];own=[c for c in claims if c['job']==job.name and c['session']=='P'];assert len(own)==1 and own[0]['account']==account and own[0]['status']=='claimed'
metadata=json.loads((job/'kernel/kernel-metadata.json').read_text());assert metadata['is_private'] is True and metadata['id']==run['kernel_slug']
assert digest(job/'kernel/notebook.ipynb')==run['notebook_sha256'] and digest(job/'dataset/bundle.tar.gz')==run['archive_sha256']
if action=='dataset':args=['datasets','create','-p',str(job/'dataset'),'-t'];prefix='dataset-create'
elif action=='ready':args=['datasets','status',metadata['dataset_sources'][0]];prefix='dataset-ready-'+datetime.now().strftime('%H%M%S')
else:
 ready=sorted(job.glob('dataset-ready-*.json'));assert ready and 'ready' in json.loads(ready[-1].read_text())['stdout'].lower()
 assert json.loads((job/'local-ready.json').read_text())['status']=='PASS'
 args=['kernels','push','-p',str(job/'kernel'),'--accelerator','NvidiaTeslaT4','--timeout',str(run['gpu_budget_seconds'])];prefix='kernel-push'
receipt=job/(prefix+'.json');attempt=job/(prefix+'-attempted.json');assert not receipt.exists() and not attempt.exists();atomic_write(attempt,{'time':now(),'action':action,'account':account,'args':args,'private':True})
folder=Path(json.loads(Path('kaggle/accounts.local.json').read_text())[account]).expanduser();env={**os.environ,'KAGGLE_CONFIG_DIR':str(folder),'KAGGLE_API_TOKEN':(folder/'access_token').read_text().strip()}
r=subprocess.run([str(Path('~/.kaggle-venv/bin/kaggle').expanduser()),*args],env=env,capture_output=True,text=True,timeout=240)
result={'time':now(),'action':action,'account':account,'exit':r.returncode,'stdout':r.stdout,'stderr':r.stderr};atomic_write(receipt,result)
print(json.dumps({'action':action,'exit':r.returncode,'stdout':r.stdout[-1800:],'receipt':str(receipt)}),flush=True)
assert r.returncode==0,'Remote action failed; inspect receipt, never blindretry'
if action=='push':
 stamp=result['time'];next_poll=(datetime.fromisoformat(stamp)+timedelta(minutes=10)).isoformat(timespec='seconds')
 with edit_claims(handoff='research/lifemate/P-NOW.md') as d:
  own=[c for c in d['claims'] if c['job']==job.name and c['session']=='P'];assert len(own)==1 and own[0]['status']=='claimed';own[0].update(status='running',submitted_at=stamp,last_status_at=stamp,next_status_after=next_poll)
 run.update(status='PUSHED',submitted_at=stamp,last_status_at=stamp,next_status_after=next_poll,kernel_push_receipt=str(receipt));atomic_write(job/'run.json',run)
 def update(s):
  record=next(r for r in s['kaggle_jobs'] if r['id']==job.name);record.update(status='PUSHED',submitted_at=stamp,next_status_after=next_poll);s['next_step']='Wait10min then checkP5Kaggle; build exact MMR Docker and research during wait';s['p2_v5']['phase']='v11-P5-pushed';return s
 update_state('outputs/autopilot-state.json',update)
