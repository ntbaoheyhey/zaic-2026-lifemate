import json,os
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
mapping=json.loads(Path('kaggle/accounts.local.json').read_text());rows=[]
folder=Path(mapping['acc1']).expanduser();os.environ['KAGGLE_CONFIG_DIR']=str(folder);os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
from kaggle.api.kaggle_api_extended import KaggleApi
path=Path('work/v23a/v234-all-quotas.json')
for n in [i for i in range(1,22) if i != 13]:
 account=f'acc{n}';folder=Path(mapping[account]).expanduser();os.environ['KAGGLE_CONFIG_DIR']=str(folder);os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
 try:
  api=KaggleApi();api.authenticate();q=api.quota_view().gpu_quota
  row={'account':account,'remaining_hours':(q.total_time_allowed-q.time_used-q.time_reserved).total_seconds()/3600,'reserved_hours':q.time_reserved.total_seconds()/3600,'used_hours':q.time_used.total_seconds()/3600,'total_hours':q.total_time_allowed.total_seconds()/3600,'time':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),'source':'LIVE_KAGGLE_API'}
 except Exception as error:row={'account':account,'error_type':type(error).__name__}
 rows.append(row);print(json.dumps(row),flush=True)
 b=json.loads(Path('outputs/handoff/v22/B2A.json').read_text())
 path.write_text(json.dumps({'session':'A','authorization':'USER-APPROVED v23.4-AB','accounts':rows,'released_to_A':b.get('released_to_A',[]),'complete':len(rows)==20 and all('remaining_hours' in r for r in rows)},indent=2)+'\n')
