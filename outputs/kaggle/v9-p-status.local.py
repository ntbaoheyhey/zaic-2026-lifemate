import datetime as dt
import json,os,re,subprocess,sys
from pathlib import Path
sys.path.insert(0,'scripts')
from autopilot_state import atomic_write,now,update_state
from kaggle_claims import edit_claims
job=sys.argv[1];root=Path('outputs/kaggle')/job
r=json.loads((root/'run.json').read_text());meta=json.loads((root/'kernel/kernel-metadata.json').read_text())
assert r['session']=='P'
if dt.datetime.now().astimezone()<dt.datetime.fromisoformat(r['next_status_after']):
    print(json.dumps({'queried':False,'next_status_after':r['next_status_after']}));sys.exit(0)
if r['status'] in {'COMPLETE','ERROR','CANCELLED'}:
    print(json.dumps({'queried':False,'terminal':r['status']}));sys.exit(0)
c=Path(json.loads(Path('kaggle/accounts.local.json').read_text())[r['account']]).expanduser()
env=dict(os.environ,KAGGLE_CONFIG_DIR=str(c),KAGGLE_API_TOKEN=(c/'access_token').read_text().strip())
cli=str(Path('~/.kaggle-venv/bin/kaggle').expanduser());stamp=now();tag=dt.datetime.now().strftime('%Y%m%dT%H%M%S')
x=subprocess.run([cli,'kernels','status',meta['id']],env=env,capture_output=True,text=True,timeout=55)
atomic_write(root/('status-'+tag+'.local.json'),dict(at=stamp,exit=x.returncode,stdout=x.stdout,stderr=x.stderr))
m=re.search(r'KernelWorkerStatus\.([A-Z_]+)',x.stdout);status=m[1] if m and x.returncode==0 else 'UNKNOWN'
next_at=(dt.datetime.fromisoformat(stamp)+dt.timedelta(minutes=10)).isoformat(timespec='seconds')
r.update(last_status_at=stamp,next_status_after=next_at,last_remote_status=status)
if status!='UNKNOWN':r['status']=status
atomic_write(root/'run.json',r)
with edit_claims(handoff='research/lifemate/HANDOFF.md') as d:
    c=next(c for c in d['claims'] if c['job']==job);assert c['session']=='P'
    c.update(last_status_at=stamp,next_status_after=next_at,last_remote_status=status)
    if status in {'COMPLETE','ERROR','CANCELLED'}:c.update(status='done' if status=='COMPLETE' else 'failed',completed_at=stamp)
def update(s):
    j=next(j for j in s['kaggle_jobs'] if j['id']==job);j.update(status=status,last_status_at=stamp,next_status_after=next_at)
    return s
update_state('outputs/autopilot-state.json',update)
p=Path('research/lifemate/P-NOW.md');lines=p.read_text().splitlines();lines[0]='# P-NOW — v9 ACTIVE, '+stamp
for i,line in enumerate(lines):
    if 'Notebook thvy2507/notebook-zaic26-'+job in line:lines[i]='Notebook '+meta['id']+'; '+status+' lúc '+stamp+'; status tiếp '+next_at
p.write_text('\n'.join(lines)+'\n')
print(json.dumps(dict(job=job,account=r['account'],status=status,checked_at=stamp,next_status_after=next_at)),flush=True)
x=subprocess.run([cli,'kernels','logs',meta['id']],env=env,capture_output=True,text=True,timeout=55)
atomic_write(root/('logs-'+tag+'.local.json'),dict(at=now(),exit=x.returncode,stdout=x.stdout,stderr=x.stderr))
print(json.dumps({'logs_exit':x.returncode,'logs_tail':x.stdout[-1500:],'error':x.stderr[-250:]}),flush=True)
