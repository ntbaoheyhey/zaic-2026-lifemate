import datetime,json,os,sys
from pathlib import Path
account='acc13'
folder=Path(json.loads(Path('kaggle/accounts.local.json').read_text())[account]).expanduser()
token=(folder/'access_token').read_text().strip()
os.environ['KAGGLE_API_TOKEN']=token
os.environ['KAGGLE_CONFIG_DIR']=str(folder)
from kaggle.api.kaggle_api_extended import KaggleApi
from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
sys.path.insert(0,'outputs/kaggle/group-sharing-20261105-01')
from share_records import metadata
api=KaggleApi();api.authenticate();rows=[]
with KaggleClient(api_token=token) as c:
 req=IntrospectTokenRequest();req.token=token;owner=c.security.oauth_client.introspect_token(req).username
 for k in api.kernels_list(mine=True,page_size=100,sort_by='dateRun'):
  status=str(api.kernels_status(k.ref).status).split('.')[-1]
  if status in ('COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED'):continue
  m=metadata(c,{'kind':'kernels','ref':k.ref})
  rows.append({'job':k.ref.split('/')[-1],'owned_by_account':k.ref.split('/')[0]==owner,'status':status,'enable_gpu':m['enableGpu'],'private':m['isPrivate']})
q=api.quota_view().gpu_quota
report={'account':account,'time':datetime.datetime.now().astimezone().isoformat(),'active':rows,'reserved_gpu_hours':q.time_reserved.total_seconds()/3600,'remaining_gpu_hours':(q.total_time_allowed-q.time_used-q.time_reserved).total_seconds()/3600}
Path('work/v207-gpu-readiness/acc13-live.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report),flush=True)
