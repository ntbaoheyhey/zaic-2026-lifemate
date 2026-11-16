import datetime,json,os
from pathlib import Path
out=Path('work/v206-g1-launch-readiness/quota-1229.json');assert not out.exists()
mapping=json.loads(Path('kaggle/accounts.local.json').read_text());claims=json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims']
rows=[]
for account in sorted(mapping,key=lambda x:int(x.removeprefix('acc'))):
 folder=Path(mapping[account]).expanduser();os.environ['KAGGLE_CONFIG_DIR']=str(folder);os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
 from kaggle.api.kaggle_api_extended import KaggleApi
 api=KaggleApi();api.authenticate()
 try:
  q=api.quota_view().gpu_quota
  row={'account':account,'time':datetime.datetime.now().astimezone().isoformat(),'remaining_hours':(q.total_time_allowed-q.time_used-q.time_reserved).total_seconds()/3600,'active_local_claims':[c['job'] for c in claims if c['account']==account and c['status'] in ['running','claimed','unavailable']]}
 except Exception as e:row={'account':account,'error_type':type(e).__name__}
 rows.append(row);out.write_text(json.dumps(rows,indent=2)+'\n');print(json.dumps(row),flush=True)
