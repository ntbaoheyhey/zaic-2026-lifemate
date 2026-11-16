import json,sys,datetime
from pathlib import Path
root=Path.cwd();sys.path[:0]=[str(root/'outputs/handoff/v22/A/g1/operations-source-v1'),str(root/'scripts'),str(root/'src')]
from v25_collect import authenticate
from lifemate.run_io import atomic_json
claims=json.loads((root/'outputs/handoff/kaggle-claims.json').read_text())['claims']
dest=root/'work/v27/live-vk';dest.mkdir(exist_ok=True)
rows=[]
for n in list(range(1,13))+list(range(14,22)):
 account='acc'+str(n)
 try:
  api=authenticate(root,account);q=api.quota_view().gpu_quota
  jobs=[]
  for c in claims:
   if c.get('account')==account and c.get('status') in {'running','claimed','pushing'}:
    status=str(api.kernels_status(c['kernel_slug']).status).split('.')[-1]
    jobs.append({'job':c['job'],'session':c['session'],'status':status})
  row={'account':account,'time':datetime.datetime.now().astimezone().isoformat(),'quota_h':(q.total_time_allowed-q.time_used-q.time_reserved).total_seconds()/3600,'jobs':jobs}
  atomic_json(dest/(account+'.json'),row);rows.append(row);print(json.dumps(row),flush=True)
 except Exception as e: print(json.dumps({'account':account,'error_type':type(e).__name__,'message':str(e)[:160]}),flush=True)
atomic_json(dest/'summary.json',rows)
