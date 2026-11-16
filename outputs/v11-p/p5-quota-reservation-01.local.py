"""Read server GPU reservations; no idle inference from a zero value alone."""
import json,os,subprocess,sys
from pathlib import Path
from datetime import datetime,timezone
if len(sys.argv)==2:
 account=sys.argv[1]
 directory=Path(json.loads(Path('kaggle/accounts.local.json').read_text())[account]).expanduser()
 os.environ.update(KAGGLE_CONFIG_DIR=str(directory),KAGGLE_API_TOKEN=(directory/'access_token').read_text().strip())
 from kaggle.api.kaggle_api_extended import KaggleApi
 api=KaggleApi();api.authenticate();r=api.quota_view();q=r.gpu_quota
 def sec(x):return x.total_seconds() if x is not None else None
 print(json.dumps({'account':account,'time':datetime.now(timezone.utc).isoformat(),'used_seconds':sec(q.time_used),'reserved_seconds':sec(q.time_reserved),'total_seconds':sec(q.total_time_allowed),'pay_to_scale':q.is_pay_to_scale_enabled,'refresh_at':str(r.quota_refresh_time),'idle_verified':False}))
else:
 import concurrent.futures
 def read(a):
  r=subprocess.run([str(Path('~/.kaggle-venv/bin/python').expanduser()),__file__,a],capture_output=True,text=True,timeout=45)
  return json.loads(r.stdout) if r.returncode==0 else {'account':a,'error':'quota query failed','exit':r.returncode}
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool: rows=list(pool.map(read,['acc1','acc2','acc3','acc4']))
 output=Path('outputs/v11-p/p5-quota-reservation-01.json')
 with output.open('x') as f:json.dump({'time':datetime.now(timezone.utc).isoformat(),'rows':rows,'limitation':'Reserved quota describes running sessions; does not resolve unknown draft/queued status. No claims or remote mutations.'},f,indent=2)
 print(json.dumps(rows))
