import datetime,json,os,sys
from pathlib import Path
sys.path.insert(0,'scripts')
from kaggle_claims import edit_claims
now=datetime.datetime.now().astimezone()
claims=json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims']
mapping=json.loads(Path('kaggle/accounts.local.json').read_text())
for x in claims:
 if not x['job'].startswith('v20') or x['status'] not in ['running','claimed']:continue
 if x.get('next_status_after') and datetime.datetime.fromisoformat(x['next_status_after'])>now:
  print(x['job'],'poll not due');continue
 folder=Path(mapping[x['account']]).expanduser()
 os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
 os.environ['KAGGLE_CONFIG_DIR']=str(folder)
 from kaggle.api.kaggle_api_extended import KaggleApi
 api=KaggleApi();api.authenticate()
 status=str(api.kernels_status(x['kernel_slug']).status).split('.')[-1]
 q=api.quota_view().gpu_quota
 remaining=(q.total_time_allowed-q.time_used-q.time_reserved).total_seconds()/3600
 evidence={'at':now.isoformat(),'job':x['job'],'account':x['account'],'status':status,'quota_remaining':remaining}
 p=Path('outputs/kaggle')/x['job']/('status-'+now.strftime('%Y%m%d-%H%M%S')+'.json')
 p.write_text(json.dumps(evidence,indent=2)+'\n')
 with edit_claims(handoff='research/lifemate/V20-NOW.md') as doc:
  c=next(c for c in doc['claims'] if c['job']==x['job'])
  c.update(last_verified_at=now.isoformat(),last_remote_status=status,next_status_after=(now+datetime.timedelta(minutes=15)).isoformat(),quota_remaining_after=remaining)
 print(json.dumps(evidence))
