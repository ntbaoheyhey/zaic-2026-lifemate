import json,os,sys
from datetime import datetime,timedelta
from pathlib import Path
sys.path.insert(0,'scripts')
from check_training_jobs import query,parse_status,TERMINAL
from kaggle_claims import edit_claims
from lifemate.run_io import atomic_json

now=datetime.now().astimezone(); stamp=now.isoformat(timespec='seconds')
space=os.statvfs('.'); free_gib=round(space.f_bavail*space.f_frsize/1024**3)
bus=Path('outputs/handoff/v13'); job='v13-eng-t007-pair-01'
claims=json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims']
claim=next(c for c in claims if c['job']==job and c['session']=='ENG')
status=claim.get('remote_status'); receipt=None
next_check=claim.get('next_status_after')
if claim['status']=='running' and now>=datetime.fromisoformat(next_check):
 with edit_claims(handoff='research/lifemate/ENG-NOW.md') as doc:
  c=next(c for c in doc['claims'] if c['job']==job and c['session']=='ENG')
  if now<datetime.fromisoformat(c['next_status_after']): raise RuntimeError('Check already reserved')
  c['last_status_at']=stamp
  next_check=(now+timedelta(minutes=10)).isoformat(timespec='seconds')
  c['next_status_after']=next_check
 response=query({'id':job,'account':'acc8','slug':claim['kernel_slug'].split('/')[-1]})
 if response.returncode: raise RuntimeError('Kaggle status query failed; output withheld')
 status=parse_status(response.stdout)
 receipt=Path('outputs/kaggle')/job/('status-'+now.strftime('%Y%m%dT%H%M%S')+'.json')
 atomic_json(receipt,{'time':stamp,'account':'acc8','status':status,'response':{'status':status}})
 with edit_claims(handoff='research/lifemate/ENG-NOW.md') as doc:
  c=next(c for c in doc['claims'] if c['job']==job and c['session']=='ENG')
  c['remote_status']=status
  if status in TERMINAL:
   c['status']='done' if status=='COMPLETE' else 'failed'; c['finished_at']=stamp
   c['note']+=' Terminal observed; exact billed GPU hours pending.'
lock=bus/'.lockdir'; lock.mkdir()
try:
 if receipt:
  p=bus/'tickets/T-007.json'; ticket=json.loads(p.read_text()); ticket['implementation'].update(remote_status=status,next_check=next_check,last_status_receipt=str(receipt)); atomic_json(p,ticket)
 teacher=json.loads(Path('outputs/v13-eng/t005-pilot-01/run.json').read_text())
 atomic_json(bus/'heartbeat-ENG.json',{'time':stamp,'current_ticket':'T005/T007 terminal monitoring; T012 accepted; no further approved implementation','next_check':(now+timedelta(minutes=5)).isoformat(timespec='seconds'),'state':'active'})
finally: lock.rmdir()
p=Path('research/lifemate/ENG-NOW.md'); text=p.read_text().splitlines(); text=[('- Updated: '+stamp+f'; main codex/lifemate-autopilot; disk{free_gib}GiB.') if l.startswith('- Updated:') else ('- Next: acc8 status after'+str(next_check)+'; monitor T005 until100terminal, then frozenmetrics and ARCHaudit.') if l.startswith('- Next:') else ('- T007 acc8 private notebookv1 '+str(status)+'; nextstatus'+str(next_check)+'; exactmanifest32452620 unchanged.') if l.startswith('- T007 acc8 ') else l for l in text]; tmp=p.with_suffix('.tmp'); tmp.write_text('\n'.join(text)+'\n'); os.replace(tmp,p)
print(json.dumps({'time':stamp,'T005':{'status':teacher['status'],'completed_slots':teacher['completed_slots']},'T007':status,'queried':bool(receipt),'next_remote_check':next_check,'new_inbox_items':(bus/'INBOX-ENG.md').read_text().count('## [new]')}))
