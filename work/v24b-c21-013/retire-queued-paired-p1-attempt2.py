"""Retire only the exact owned queued session after the registered review time."""
import datetime
import importlib.util
import json
import os
import signal
import subprocess
import time
from pathlib import Path
from kaggle_common import BUS,atomic_json,authenticate,edit_claims,load,locked,now,sha
from kaggle_claims import quota_usage
root=Path('outputs/release/v24-solution1-c21-013')
assert now() >= datetime.datetime.fromisoformat('2026-11-15T00:30:00+07:00')
identity=load(root/'paired-p1-attempt2-session-identity.json')
assert identity['job']=='v24b-s1-c21-013-paired-p1-02'
assert identity['session']=='V24B' and identity['account']=='acc20'
prepared=load(root/'paired-p1-attempt3-preparation.json')
assert prepared['retry_of']==identity['job']
assert sha(root/'source-correction.json')==prepared['source_correction_sha256']
spec=importlib.util.spec_from_file_location('session_identity',Path('../../scripts/v24_session_stop.py'))
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
api,_=authenticate(identity['account'])
with api.build_kaggle_client() as client:
 backend=module.Backend(client)
 claim=next(c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job']==identity['job'])
 assert all(claim[k]==identity[k] for k in ('job','account','session','kernel_slug','notebook_version'))
 status=backend.status(claim)
 if status!='QUEUED':
  print(json.dumps({'job':claim['job'],'status':status,'cancel_called':False,'reason':'Preserve a started or terminal job'}),flush=True)
  raise SystemExit(0)
 assert backend.session_id(claim)==identity['kernel_session_id']
 # Stop only the waiting local continuation before changing its input job.
 finisher=load(root/'finish-watch.json')
 assert finisher['status']=='WAITING_FOR_CORRECTED_COLLECTION' and not finisher.get('completed')
 command=subprocess.check_output(['ps','-p',str(finisher['pid']),'-o','command='],text=True)
 assert 'work/v24b-c21-013/finish-verified-s1.py' in command
 os.kill(finisher['pid'],signal.SIGINT)
 for _ in range(30):
  if load(root/'finish-watch.json')['status']=='STOPPED_NEEDS_REVIEW':break
  time.sleep(1)
 else:raise RuntimeError('Continuation did not stop; cancellation not attempted')
 # Stop only our collector before changing this claim; no GPU worker is touched here.
 watcher=load(root/'qualification-watch.json')
 assert watcher['status']=='RUNNING'
 pid=watcher['pid']
 command=subprocess.check_output(['ps','-p',str(pid),'-o','command='],text=True)
 assert 'work/v24b-c21-013/watch-relocated-qualification.py' in command
 os.kill(pid,signal.SIGINT)
 for _ in range(30):
  if load(root/'qualification-watch.json')['status']!='RUNNING':break
  time.sleep(1)
 else:raise RuntimeError('Collector did not stop; cancellation not attempted')
 with locked(BUS/'B-NOW.md'):
  p=BUS/'B-NOW.md';lines=p.read_text().splitlines();lines[3]='Current action: retire exact own queued pairedp1 after00:30 review;no replacement before terminal collection.';lines[-1]='Updated: '+now().isoformat();p.write_text('\n'.join(lines)+'\n')
 with edit_claims(handoff=str(BUS/'B-NOW.md')) as document:
  current=next(c for c in document['claims'] if c['job']==identity['job'])
  assert current['session']=='V24B' and current['status']=='running'
  assert backend.session_id(current)==identity['kernel_session_id']
  status=backend.status(current)
  if status!='QUEUED':
   print(json.dumps({'status':status,'cancel_called':False,'collector_stopped':True}),flush=True)
   raise SystemExit(0)
  record={**identity,'reviewed_at':now().isoformat(),'pre_cancel_status':status,'cancel_called':False,'reason':'Queued since23:01 through registered00:30 review; A explicitly released idle acc1 until07:30; exact third attempt prepared'}
  action=root/'paired-p1-attempt2-queue-retirement.json'
  assert not action.exists()
  atomic_json(action,record)
  backend.cancel(identity['kernel_session_id'])
  record.update(cancel_called=True,cancel_requested_at=now().isoformat())
  atomic_json(action,record)
  current['cancel_requested_at']=record['cancel_requested_at']
 for _ in range(30):
  status=backend.status(claim)
  if status in {'CANCELLED','CANCEL_ACKNOWLEDGED','ERROR','COMPLETE'}:break
  time.sleep(1)
 assert status in {'CANCELLED','CANCEL_ACKNOWLEDGED'}, 'Preserve diagnostics and reconcile terminal status before any replacement'
 q=api.quota_view().gpu_quota
 remaining=(q.total_time_allowed-q.time_used).total_seconds()/3600
 usage=quota_usage(claim,remaining)
 out=Path('outputs/kaggle')/claim['job']/'collected'
 out.mkdir(exist_ok=True)
 terminal={'job':claim['job'],'time':now().isoformat(),'remote_status':status,'mode':'paired','source_commit':prepared['source_commit'],'status':'CANCELLED_QUEUED_SESSION_COLLECTED','kernel_session_id':identity['kernel_session_id'],'pre_cancel_status':'QUEUED','notebook_version':1,'weights_downloaded':False,'quota_remaining_after':remaining,**usage,'gpu_usage_note':'Overlapping account consumption is not attributed to this cancelled session; no RUNNING observation exists'}
 assert not (out/'terminal.json').exists()
 atomic_json(out/'terminal.json',terminal)
 atomic_json(out/'collection.json',{**terminal,'files_sha256':{'terminal.json':sha(out/'terminal.json')}})
 with edit_claims(handoff=str(BUS/'B-NOW.md')) as document:
  current=next(c for c in document['claims'] if c['job']==claim['job'])
  assert current['session']=='V24B'
  current.update(status='done',collected_at=terminal['time'],last_remote_status=status,quota_remaining_after=remaining,**usage)
 record.update(status='TERMINAL_COLLECTED',terminal_receipt=str(out/'terminal.json'),terminal_sha256=sha(out/'terminal.json'))
 atomic_json(action,record)
 print(json.dumps({'job':claim['job'],'status':status,'collected':True,'cancel_called':True,'replacement_launched':False}),flush=True)
