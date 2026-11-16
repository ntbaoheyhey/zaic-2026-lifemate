import datetime,json,os
from pathlib import Path
mapping=json.loads(Path('kaggle/accounts.local.json').read_text());claims=json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims'];rows=[]
for jobid in ['v20-f1-b-01','v20-f2-b-01','v20-g1-b-02']:
 claim=next((c for c in claims if c['job']==jobid),None)
 if not claim:continue
 folder=Path(mapping[claim['account']]).expanduser();os.environ['KAGGLE_CONFIG_DIR']=str(folder);os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
 from kaggle.api.kaggle_api_extended import KaggleApi
 api=KaggleApi();api.authenticate()
 try:status=str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
 except Exception as e:status=type(e).__name__
 row={'time':datetime.datetime.now().astimezone().isoformat(),'account':claim['account'],'job':jobid,'remote_status':status,'cap_hours':claim['gpu_hours_estimate'],'sharing_verified':(Path('outputs/kaggle')/jobid/'launch/privacy.json').exists()};rows.append(row);print(json.dumps(row),flush=True)
Path('work/v208/status-resume-1723.json').write_text(json.dumps(rows,indent=2)+'\n')
