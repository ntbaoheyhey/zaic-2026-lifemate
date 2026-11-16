import os,json,datetime
from pathlib import Path
m=json.loads(Path('kaggle/accounts.local.json').read_text())
c=Path(m['acc11']).expanduser()
os.environ['KAGGLE_CONFIG_DIR']=str(c)
os.environ['KAGGLE_API_TOKEN']=(c/'access_token').read_text().strip()
from kaggle.api.kaggle_api_extended import KaggleApi
api=KaggleApi();api.authenticate()
r={'time':datetime.datetime.now().astimezone().isoformat(),'account':'acc11'}
q=api.quota_view().gpu_quota
r['remaining_hours']=(q.total_time_allowed-q.time_used-q.time_reserved).total_seconds()/3600
r['reserved_hours']=q.time_reserved.total_seconds()/3600
ref=json.loads(Path('kaggle/jobs/v20-i13-lr-b-01/kernel/kernel-metadata.json').read_text())['id']
try:
 files,cursor=api.kernels_output(ref+'/1','work/v2010-i15/source-access',file_pattern=r'^fit/adapter/adapter_config[.]json$',quiet=True,force=False,page_size=100)
 r.update(checkpoint_metadata_read=bool(files) and not cursor)
except Exception as e:
 r.update(checkpoint_metadata_read=False,error=type(e).__name__,message=str(e).replace(ref.split('/')[0],'<account>'),http_status=getattr(getattr(e,'response',None),'status_code',None))
Path('work/v2010-i15/access.json').write_text(json.dumps(r,indent=2)+'\n')
print(json.dumps(r))
