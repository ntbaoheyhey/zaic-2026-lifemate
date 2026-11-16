import datetime,json,os,sys
from pathlib import Path
from zoneinfo import ZoneInfo
sys.path.insert(0,'scripts')
from kaggle_claims import edit_claims
now=datetime.datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
claims=json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims']
mapping=json.loads(Path('kaggle/accounts.local.json').read_text())
rows=[]
for claim in claims:
 if not claim['job'].startswith('v20-') or claim['status'] not in ('running','claimed'):continue
 due=claim.get('next_status_after')
 if due and datetime.datetime.fromisoformat(due)>now:continue
 folder=Path(mapping[claim['account']]).expanduser();os.environ['KAGGLE_CONFIG_DIR']=str(folder);os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
 from kaggle.api.kaggle_api_extended import KaggleApi
 api=KaggleApi();api.authenticate();status=str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
 row={'time':datetime.datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),'job':claim['job'],'account':claim['account'],'status':status};rows.append(row)
 with edit_claims(handoff='research/lifemate/V20-NOW.md') as doc:
  current=next(c for c in doc['claims'] if c['job']==claim['job']);current.update(last_verified_at=row['time'],last_remote_status=status,next_status_after=(now+datetime.timedelta(minutes=15)).isoformat())
 print(json.dumps(row),flush=True)
if rows:
 Path('work/v205-r03/status-'+now.strftime('%H%M%S')+'.json').write_text(json.dumps(rows,indent=2)+'\n')
else:print('No active job check due yet')
