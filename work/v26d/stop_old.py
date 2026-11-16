import json,sys
from pathlib import Path
from datetime import datetime
root=Path('/Users/bao/Documents/ChatGPT/zaic')
sys.path[:0]=[str(root/'scripts'),str(root/'.worktrees/laneD/scripts'),str(root/'.worktrees/laneD/src')]
from v24_session_stop import Backend,TERMINAL
from v25_collect import authenticate,collect
from kaggle_claims import edit_claims
from lifemate.run_io import atomic_json
pairs={'v25d-kb-seg01':'acc5','v25d-r-synth-corrected-p0-03':'acc7','v25d-r-train-p1-03':'acc9'}
rows=[]
for job,account in pairs.items():
 claims=json.loads((root/'outputs/handoff/kaggle-claims.json').read_text())['claims']
 c=next(x for x in claims if x['job']==job)
 assert c['session']=='V25D' and c['account']==account and c['notebook_version']==1
 api=authenticate(root,account)
 receipt={'job':job,'account':account,'time':datetime.now().astimezone().isoformat(),'authorization':'User v26-D D0: stop old KB and R work; no analysis'}
 with api.build_kaggle_client() as client:
  backend=Backend(client);status=backend.status(c);receipt['before_status']=status
  if status not in TERMINAL:
   assert status in {'RUNNING','QUEUED'}
   sid=backend.session_id(c);receipt['kernel_session_id']=sid
   atomic_json(root/f'outputs/handoff/v22/v26D-stop-{job}.json',receipt)
   backend.cancel(sid);receipt['cancel_requested_at']=datetime.now().astimezone().isoformat()
  receipt['after_status']=backend.status(c)
 atomic_json(root/f'outputs/handoff/v22/v26D-stop-{job}.json',receipt)
 with edit_claims(root/'outputs/handoff/kaggle-claims.json',timeout=30,handoff=str(root/'outputs/handoff/v22/D-NOW.md')) as doc:
  entry=next(x for x in doc['claims'] if x['job']==job)
  entry.update(v26_stop_receipt=f'outputs/handoff/v22/v26D-stop-{job}.json',v26_stop_authorization=receipt['authorization'])
  if receipt.get('cancel_requested_at'):entry['cancel_requested_at']=receipt['cancel_requested_at']
 result=collect(root,job,api=api)
 print(json.dumps({'job':job,'status':result['remote_status'],'files':len(result.get('files_sha256',{}))}),flush=True)
 rows.append(result)
atomic_json(root/'outputs/handoff/v22/v26D-D0-collection.json',{'jobs':rows,'analysis_performed':False})
