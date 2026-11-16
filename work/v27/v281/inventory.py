"""Read complete account inventory for failed admission; never mutate claims/jobs."""
import sys,json
from common import ROOT,HERE,load,now,write
sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'outputs/handoff/v22/A/g1/operations-source-v1'),str(ROOT/'outputs/kaggle/group-sharing-20261105-01')]
from v25_collect import authenticate
from share_records import metadata
account=sys.argv[1];api=authenticate(ROOT,account);rows=[];page=1
claims=load(ROOT/'outputs/handoff/kaggle-claims.json')['claims']
while True:
 kernels=api.kernels_list(mine=True,page=page,page_size=100,sort_by='dateRun')
 for k in kernels:
  if not k.ref:continue
  try:status=str(api.kernels_status(k.ref).status).split('.')[-1]
  except Exception as e:
   if getattr(getattr(e,'response',None),'status_code',None)!=404:raise
   status='NO_SAVED_SESSION_404'
  row={'ref':k.ref,'status':status,'claims':[{x:c.get(x) for x in ('job','status','session','last_remote_status','collected_at','account')} for c in claims if c.get('kernel_slug')==k.ref]}
  if status not in ('COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED'):
   with api.build_kaggle_client() as client:d=metadata(client,{'kind':'kernels','ref':k.ref})
   row['detail']={x:d.get(x) for x in ('currentVersionNumber','enableGpu','isPrivate','lastRunTime')}
  rows.append(row)
 if len(kernels)<100:break
 page+=1
q=api.quota_view().gpu_quota;out=HERE/(account+'-inventory-'+now().strftime('%H%M%S')+'.json')
write(out,{'time':now().isoformat(),'account':account,'rows':rows,'quota':q.to_dict()})
print(json.dumps({'account':account,'inventory_file':str(out.relative_to(ROOT)),'nonterminal':[{'status':r['status'],'claims':r['claims'],'detail':r.get('detail')} for r in rows if r['status'] not in ('COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED')]}))
