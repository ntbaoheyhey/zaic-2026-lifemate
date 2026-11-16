"""Bounded current-turn collection of already submitted B jobs; never launches."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from kaggle_common import BUS,atomic_json,load,locked,now

root=Path('outputs/release/v24-solution1-c21-013')
receipt=root/'qualification-watch.json'
corrected=[row['job'] for row in load(root/'source-correction.json')['jobs']]
retry=load(root/'paired-p1-relocation-launch.json')
assert retry['status']=='SUBMITTED_PRIVATE_GROUP_SHARED'
assert retry['retry_of'] in corrected
corrected=[retry['job'] if job==retry['retry_of'] else job for job in corrected]
last_retry=load(root/'paired-p1-attempt3-launch.json')
assert last_retry['status']=='SUBMITTED_PRIVATE_GROUP_SHARED'
assert last_retry['retry_of']==retry['job']
corrected=[last_retry['job'] if job==last_retry['retry_of'] else job for job in corrected]
jobs=['v24b-s1-notebook-p0-01','v24b-s1-p50-p1-02',*corrected]
env=dict(os.environ,PYTHONPATH='work/v24b:scripts:src')
terminal={'COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED'}

def run(script,*args):
 result=subprocess.run([sys.executable,'work/v24b/'+script,*args],env=env,text=True,capture_output=True,timeout=420)
 with (root/'qualification-watch.log').open('a') as stream:
  stream.write(result.stdout+result.stderr)
 if result.returncode:
  if 'Shared Kaggle claims lock remained busy' in result.stderr:
   print(json.dumps({'status':'RETRY_SHARED_LOCK','script':script}),flush=True)
   return False
  raise RuntimeError(script+' failed; inspect qualification-watch.log')
 if script!='monitor.py' and result.stdout.strip():print(result.stdout.strip(),flush=True)
 return True

with locked(receipt):
 if receipt.exists():
  old=load(receipt)
  if old.get('status')=='RUNNING':
   try:os.kill(old['pid'],0)
   except ProcessLookupError:pass
   else:raise RuntimeError('A qualification collector is already alive')
  backup=receipt.with_name('qualification-watch-'+now().strftime('%Y%m%dT%H%M%S')+'.json')
  assert not backup.exists();backup.write_bytes(receipt.read_bytes())
 record={'time':now().isoformat(),'status':'RUNNING','pid':os.getpid(),'jobs':jobs,'new_launches':False,'source_changes':False,'seal_allowed':False}
 atomic_json(receipt,record)
 with locked(BUS/'B-NOW.md'):
  p=BUS/'B-NOW.md';lines=p.read_text().splitlines();lines[3]='Current action: scoped qualification watcher owns collection;check corrected-root qualification-watch.json PID before manual collection.';lines[6]='Collector monitors five submitted jobs only;retry shared-lock contention;no launches/builds/gate changes.';lines[-1]='Updated: '+now().isoformat();p.write_text('\n'.join(lines)+'\n')
 last=None;started=time.monotonic()
 try:
  while True:
   assert time.monotonic()-started<8*3600,'Bounded watcher expired'
   if run('monitor.py'):
    claims={r['job']:r for r in load('outputs/handoff/kaggle-claims.json')['claims']}
    state={job:('COLLECTED' if (Path('outputs/kaggle')/job/'collected/collection.json').exists() else claims[job].get('last_remote_status')) for job in jobs}
    if state!=last:print(json.dumps({'time':now().isoformat(),'jobs':state}),flush=True);last=state
    for job in jobs:
     if state[job]!='COLLECTED' and state[job] in terminal:
      run('collect-s1-phase.py','--job',job)
    if all((Path('outputs/kaggle')/job/'collected/collection.json').exists() for job in corrected):
     record.update(status='CORRECTED_RUNS_COLLECTED_REVIEW_REQUIRED',finished_at=now().isoformat());break
   record['checked_at']=now().isoformat();atomic_json(receipt,record)
   time.sleep(55)
 except BaseException as error:
  record.update(status='STOPPED_NEEDS_REVIEW',finished_at=now().isoformat(),error_type=type(error).__name__,error=str(error));raise
 finally:
  atomic_json(receipt,record);print(json.dumps(record),flush=True)
