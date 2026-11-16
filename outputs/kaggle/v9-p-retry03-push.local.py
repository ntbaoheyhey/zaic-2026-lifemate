import datetime as dt
import hashlib,json,os,subprocess,sys
from pathlib import Path
sys.path.insert(0,'scripts')
from autopilot_state import atomic_write,now,update_state
from kaggle_claims import edit_claims
root=Path('outputs/kaggle/v9-p-main-pair-a152-03');job=root.name
r=json.loads((root/'run.json').read_text());m=json.loads((root/'kernel/kernel-metadata.json').read_text());pre=json.loads((root/'preflight-ready.json').read_text())
ready=json.loads((root/'dataset-ready.local.json').read_text());assert ready['exit']==0 and 'ready' in ready['stdout'].lower()
assert r['status']=='PREPARED-NOT-PUSHED' and not r.get('submitted_at')
assert r['notebook_sha256']==pre['notebook_sha256']==hashlib.sha256((root/'kernel/notebook.ipynb').read_bytes()).hexdigest()
assert m['is_private'] is True and r['account'] in {'acc2','acc4'}
assert not json.loads(Path('outputs/autopilot-state.json').read_text())['user_paused']
with edit_claims(handoff='research/lifemate/HANDOFF.md') as d:
    c=next(c for c in d['claims'] if c['job']==job)
    assert c['session']=='P' and c['status']=='claimed' and c['account']==r['account']
    assert sum(c['status'] in {'claimed','running'} and c['account']==r['account'] for c in d['claims'])==1
assert not (root/'kernel-push-attempted.local.json').exists()
atomic_write(root/'kernel-push-attempted.local.json',dict(at=now(),account=r['account'],notebook_sha256=r['notebook_sha256']))
cred=Path(json.loads(Path('kaggle/accounts.local.json').read_text())[r['account']]).expanduser()
env=dict(os.environ,KAGGLE_CONFIG_DIR=str(cred),KAGGLE_API_TOKEN=(cred/'access_token').read_text().strip())
p=subprocess.run([str(Path('~/.kaggle-venv/bin/kaggle').expanduser()),'kernels','push','-p',str(root/'kernel'),'--accelerator','NvidiaTeslaT4','-t','10800'],env=env,capture_output=True,text=True,timeout=120)
atomic_write(root/'kernel-push.local.json',dict(at=now(),exit=p.returncode,stdout=p.stdout,stderr=p.stderr))
assert p.returncode==0 and 'successfully pushed' in p.stdout.lower(),p.stdout[-500:]+p.stderr[-300:]
stamp=now();next_at=(dt.datetime.fromisoformat(stamp)+dt.timedelta(minutes=10)).isoformat(timespec='seconds')
with edit_claims(handoff='research/lifemate/HANDOFF.md') as d:
    c=next(c for c in d['claims'] if c['job']==job);assert c['status']=='claimed'
    c.update(status='running',submitted_at=stamp,next_status_after=next_at)
r.update(status='SUBMITTED',submitted_at=stamp,notebook_version=1,next_status_after=next_at);atomic_write(root/'run.json',r)
def update(s):
    j=next(j for j in s['kaggle_jobs'] if j['id']==job);j.update(status='SUBMITTED',submitted_at=stamp,next_status_after=next_at,notebook_version=1,claim_status='running')
    s['v9_P']['stage']='V2-retry03-running;V4-Mac-audio-running'
    return s
update_state('outputs/autopilot-state.json',update)
p=Path('research/lifemate/P-NOW.md');lines=p.read_text().splitlines();lines[0]='# P-NOW — v9 ACTIVE, '+stamp
lines[7]=f"V2 retry03 SUBMITTED {stamp},{r['account']} quota{r['quota_remaining_at_claim']:.2f}h;private,T4×2/FP16,cap3h;smoke20×2 rồi audio152×2."
lines[8]='Notebook '+m['id']+';sharedworker,watchdog30 giữ actualcalls;status tiếp '+next_at
lines[10]='notebookSHA '+r['notebook_sha256']+';CPU2/preflight4 PASS;run.json tại outputs/kaggle/'+job
p.write_text('\n'.join(lines)+'\n')
print(json.dumps(dict(job=job,account=r['account'],status='SUBMITTED',private=True,submitted_at=stamp,next_status_after=next_at,url='https://www.kaggle.com/code/'+m['id'])),flush=True)
