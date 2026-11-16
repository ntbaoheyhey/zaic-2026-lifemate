import datetime,json,os,sys
from pathlib import Path
from zoneinfo import ZoneInfo
sys.path.insert(0,'scripts')
from kaggle_claims import edit_claims
from kaggle.api.kaggle_api_extended import KaggleApi
now=datetime.datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')); rows=[]
claims=json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims']; mapping=json.loads(Path('kaggle/accounts.local.json').read_text())
for c in claims:
 if not c['job'].startswith('v20-'): continue
 folder=Path(mapping[c['account']]).expanduser(); os.environ['KAGGLE_CONFIG_DIR']=str(folder); os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
 api=KaggleApi(); api.authenticate()
 try: status=str(api.kernels_status(c['kernel_slug']).status).split('.')[-1]
 except Exception as e: status='CHECK_ERROR_'+type(e).__name__
 collected=(Path('outputs/kaggle')/c['job']/'collected/collection.json').exists()
 row={'time':now.isoformat(),'job':c['job'],'account':c['account'],'status':status,'collection_exists':collected}; rows.append(row); print(json.dumps(row),flush=True)
 if c['status'] in ['running','claimed'] and not status.startswith('CHECK_ERROR'):
  with edit_claims(handoff='research/lifemate/V20-NOW.md') as doc:
   d=next(x for x in doc['claims'] if x['job']==c['job']); d.update(last_verified_at=now.isoformat(),last_remote_status=status,next_status_after=(now+datetime.timedelta(minutes=15)).isoformat())
Path('work/v206-resume-1149/claims-status.json').write_text(json.dumps(rows,indent=2)+'\n')
