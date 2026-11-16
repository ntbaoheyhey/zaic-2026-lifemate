import json,os,sys
from pathlib import Path
sys.path.insert(0,'outputs/kaggle/group-sharing-20261105-01')
from share_records import metadata
from kaggle.api.kaggle_api_extended import KaggleApi
mapping=json.loads(Path('kaggle/accounts.local.json').read_text());f=Path(mapping['acc2']).expanduser()
os.environ['KAGGLE_CONFIG_DIR']=str(f);os.environ['KAGGLE_API_TOKEN']=(f/'access_token').read_text().strip()
api=KaggleApi();api.authenticate();q=api.quota_view().gpu_quota
print(json.dumps({'account':'acc2','remaining_hours':(q.total_time_allowed-q.time_used-q.time_reserved).total_seconds()/3600,'reserved_hours':q.time_reserved.total_seconds()/3600}),flush=True)
rows=[]
for k in api.kernels_list(mine=True,page_size=100,sort_by='dateRun'):
 if not k.ref:continue
 try:s=str(api.kernels_status(k.ref).status).split('.')[-1]
 except Exception as e:
  if getattr(getattr(e,'response',None),'status_code',None)!=404:raise
  s='NO_SAVED_SESSION_404'
 if s in ('COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED'):continue
 with api.build_kaggle_client() as c:m=metadata(c,{'kind':'kernels','ref':k.ref})
 row={'kernel':k.to_dict(),'status':s,'metadata':m};rows.append(row)
 print(json.dumps({'account':'acc2','slug':k.ref.split('/')[-1],'status':s,'enable_gpu':m['enableGpu'],'last_run':k.to_dict().get('lastRunTime'),'metadata_keys':list(m)}),flush=True)
Path('work/v21/c3-c1200-acc2-inventory.private.json').write_text(json.dumps(rows,indent=2,default=str)+'\n')
