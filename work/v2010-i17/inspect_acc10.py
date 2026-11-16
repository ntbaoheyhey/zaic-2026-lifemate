import datetime,json,os,sys
from pathlib import Path
sys.path.insert(0,'outputs/kaggle/group-sharing-20261105-01')
from share_records import metadata
mapping=json.loads(Path('kaggle/accounts.local.json').read_text());folder=Path(mapping['acc10']).expanduser()
os.environ['KAGGLE_CONFIG_DIR']=str(folder);os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
from kaggle.api.kaggle_api_extended import KaggleApi
api=KaggleApi();api.authenticate()
rows=[]
for n,kernel in enumerate(api.kernels_list(mine=True,page_size=100,sort_by='dateRun')):
 if not kernel.ref:continue
 try:status=str(api.kernels_status(kernel.ref).status).split('.')[-1]
 except Exception as error:
  code=getattr(getattr(error,'response',None),'status_code',None)
  if code!=404:raise
  status='NO_SAVED_SESSION_404'
 if status in {'COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED'}:continue
 with api.build_kaggle_client() as client:info=metadata(client,{'kind':'kernels','ref':kernel.ref})
 row={'index':n,'status':status,'kernel':json.loads(kernel.to_json()),'metadata':info};rows.append(row)
 print(json.dumps({'index':n,'status':status,'enable_gpu':info['enableGpu'],'kernel_keys':list(row['kernel']),'metadata_keys':list(info)}),flush=True)
q=api.quota_view().gpu_quota
p=Path('work/v2010-i17/acc10-live-inventory.private.json');p.write_text(json.dumps({'time':datetime.datetime.now().astimezone().isoformat(),'unresolved':rows,'quota':q.to_dict()},indent=2,default=str)+'\n');p.chmod(0o600)
print(json.dumps({'unresolved_count':len(rows),'quota_reserved_hours':q.time_reserved.total_seconds()/3600,'remaining_hours':(q.total_time_allowed-q.time_used-q.time_reserved).total_seconds()/3600}),flush=True)
