import datetime,json,os
from pathlib import Path
mapping=json.loads(Path('kaggle/accounts.local.json').read_text());out=[]
for name in ['acc1','acc2','acc3','acc5','acc6','acc7','acc8']:
 p=Path(mapping[name]).expanduser();os.environ['KAGGLE_CONFIG_DIR']=str(p);os.environ['KAGGLE_API_TOKEN']=(p/'access_token').read_text().strip()
 from kaggle.api.kaggle_api_extended import KaggleApi
 api=KaggleApi();api.authenticate();q=api.quota_view().gpu_quota
 out.append({'account':name,'remaining':(q.total_time_allowed-q.time_used-q.time_reserved).total_seconds()/3600})
Path('outputs/handoff/v20/g2-teacher-pilot-01/accounts.local.json').write_text(json.dumps({'at':datetime.datetime.now().astimezone().isoformat(),'quota':out},indent=2))
print(json.dumps(sorted(out,key=lambda x:-x['remaining'])))
