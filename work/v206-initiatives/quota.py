import json,os,sys
from pathlib import Path
account=sys.argv[1]
folder=Path(json.loads(Path('kaggle/accounts.local.json').read_text())[account]).expanduser()
os.environ['KAGGLE_CONFIG_DIR']=str(folder);os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
from kaggle.api.kaggle_api_extended import KaggleApi
api=KaggleApi();api.authenticate();q=api.quota_view().gpu_quota
result={'account':account,'remaining':(q.total_time_allowed-q.time_used-q.time_reserved).total_seconds()/3600}
Path('work/v206-initiatives/quota-'+account+'.json').write_text(json.dumps(result)+'\n');print(json.dumps(result))
