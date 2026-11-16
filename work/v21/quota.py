import json,os,sys
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
mapping=json.loads(Path('kaggle/accounts.local.json').read_text());rows=[]
from kaggle.api.kaggle_api_extended import KaggleApi
for account in sys.argv[1:]:
 folder=Path(mapping[account]).expanduser();os.environ['KAGGLE_CONFIG_DIR']=str(folder);os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
 try:
  api=KaggleApi();api.authenticate();q=api.quota_view().gpu_quota
  row={'account':account,'remaining_hours':(q.total_time_allowed-q.time_used-q.time_reserved).total_seconds()/3600,'reserved_hours':q.time_reserved.total_seconds()/3600,'time':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()}
 except Exception as error:row={'account':account,'error_type':type(error).__name__}
 rows.append(row);print(json.dumps(row),flush=True)
Path('work/v21/quota.json').write_text(json.dumps(rows,indent=2)+'\n')
