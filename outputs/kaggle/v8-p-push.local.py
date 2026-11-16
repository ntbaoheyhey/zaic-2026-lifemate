import datetime as dt
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, 'scripts')
from autopilot_state import atomic_write, now, update_state
from kaggle_claims import edit_claims

JOB=sys.argv[1];ROOT=Path('outputs/kaggle')/JOB
run=json.loads((ROOT/'run.json').read_text())
meta=json.loads((ROOT/'kernel/kernel-metadata.json').read_text())
selection=json.loads((ROOT/'selected-account-ready.local.json').read_text())
preflight=json.loads((ROOT/'preflight-ready.json').read_text())
account=selection['account'];stamp=selection['claimed_at']
notebook_hash=hashlib.sha256((ROOT/'kernel/notebook.ipynb').read_bytes()).hexdigest()
assert run['status']=='PREPARED-NOT-PUSHED' and not run.get('submitted_at')
assert meta['is_private'] is True and run['account']==account
assert notebook_hash==run['notebook_sha256']==preflight['notebook_sha256']
assert len(preflight['layouts'])==4 and all(x['passed'] for x in preflight['layouts'])
assert preflight['model_loaded'] is False
assert json.loads(Path('outputs/autopilot-state.json').read_text())['user_paused'] is False
with edit_claims(handoff='research/lifemate/HANDOFF.md') as d:
    c=next(c for c in d['claims'] if c.get('job')==JOB and c.get('claimed_at')==stamp)
    assert c['session']=='P' and c['account']==account and c['status']=='claimed'
    assert sum(c['account']==account and c['status'] in {'claimed','running'} for c in d['claims'])==1
marker=ROOT/'kernel-push-attempted.local.json'
assert not marker.exists(), 'Previous push attempt must be reconciled before any retry'
atomic_write(marker,{'at':now(),'account':account,'notebook_sha256':notebook_hash})
credential=Path(json.loads(Path('kaggle/accounts.local.json').read_text())[account]).expanduser()
env=dict(os.environ,KAGGLE_CONFIG_DIR=str(credential),KAGGLE_API_TOKEN=(credential/'access_token').read_text().strip())
cmd=[str(Path('~/.kaggle-venv/bin/kaggle').expanduser()),'kernels','push','-p',str(ROOT/'kernel'),'--accelerator','NvidiaTeslaT4','-t',str(run['gpu_budget_seconds'])]
r=subprocess.run(cmd,env=env,capture_output=True,text=True,timeout=120)
p=ROOT/'kernel-push.local.json';atomic_write(p,{'at':now(),'exit':r.returncode,'stdout':r.stdout,'stderr':r.stderr});p.chmod(0o600)
assert r.returncode==0 and 'successfully pushed' in r.stdout.lower(), 'Push unclear: preserve claim and inspect exact kernel before retry'
t=now();deadline=(dt.datetime.fromisoformat(t)+dt.timedelta(seconds=run['gpu_budget_seconds']+600)).isoformat(timespec='seconds')
with edit_claims(handoff='research/lifemate/HANDOFF.md') as d:
    c=next(c for c in d['claims'] if c.get('job')==JOB and c.get('claimed_at')==stamp)
    assert c['status']=='claimed'
    c.update(status='running',kernel_slug=meta['id'],pushed_at=t,expected_end=deadline)
run.update(status='SUBMITTED',submitted_at=t,submission_commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),submit_exit=0,private=True,notebook_version=1,expected_end=deadline)
atomic_write(ROOT/'run.json',run)
def update(state):
    job=next(j for j in state['kaggle_jobs'] if j['id']==JOB)
    job.update(status='SUBMITTED',submitted_at=t,expected_end=deadline,claim_status='running',next_status_after=(dt.datetime.fromisoformat(t)+dt.timedelta(minutes=10)).isoformat(timespec='seconds'),notebook_version=1)
    field = 'flaconv' if 'flaconv' in JOB else ('engine_probe' if 'vllm' in JOB else 'soft_deadline')
    state['v8_P'][field]='submitted-'+JOB
    for queued in state.get('queue', []):
        if queued['id'] == JOB:
            queued.update(status='submitted', submitted_at=t, account=account)
    if JOB == 'v8-p-soft24-a152-01':
        state['v8_P']['soft152_preparation'].update(submitted=True, submitted_at=t)
    state.setdefault('share_actions',[]).append({'account':account,'job':JOB,'kernel_url':'https://www.kaggle.com/code/'+meta['id'],'dataset_sources':meta['dataset_sources'],'action':'Share notebook/dataset with Zalo AI Challenge 2026, view only; keep private.','created_at':t})
    return state
update_state('outputs/autopilot-state.json',update)
print(json.dumps({'job':JOB,'account':account,'status':'SUBMITTED','private':True,'notebook_version':1,'submitted_at':t,'gpu_budget_seconds':run['gpu_budget_seconds']}),flush=True)
