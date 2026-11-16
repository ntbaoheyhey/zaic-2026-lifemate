import concurrent.futures,datetime,json,os,re,subprocess
from pathlib import Path
from kaggle_claims import edit_claims
from lifemate.run_io import atomic_json,timestamp
now=datetime.datetime.now(datetime.timezone.utc)
accounts=json.loads(Path('kaggle/accounts.local.json').read_text())
claims=json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())
selected=[c for c in claims['claims'] if c['session']=='R' and c['status']=='running' and c['job'].startswith('v11-r3-expand-part')]
def poll(c):
 assert now>=datetime.datetime.fromisoformat(c['next_status_after'])
 out=Path('outputs/kaggle')/c['job'];p=out/'status-01.json';assert not p.exists()
 folder=Path(accounts[c['account']]).expanduser();env={**os.environ,'KAGGLE_CONFIG_DIR':str(folder),'KAGGLE_API_TOKEN':(folder/'access_token').read_text().strip()}
 proc=subprocess.run([str(Path('~/.kaggle-venv/bin/kaggle').expanduser()),'kernels','status',c['kernel_slug']],env=env,capture_output=True,text=True,timeout=55)
 raw=proc.stdout+proc.stderr;(out/'status-01.local.log').write_text(raw)
 match=re.search(r'KernelWorkerStatus\.(\w+)',raw);status=match.group(1).upper() if match else 'UNPARSED'
 d={'time':timestamp(),'job':c['job'],'account':c['account'],'exit':proc.returncode,'remote_status':status,'next_status_after':(datetime.datetime.now(datetime.timezone.utc)+datetime.timedelta(minutes=15)).isoformat()};atomic_json(p,d);return d
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:results=list(pool.map(poll,selected))
with edit_claims() as document:
 for d in results:
  c=next(x for x in document['claims'] if x['job']==d['job'] and x['session']=='R');c.update(last_status_at=d['time'],last_remote_status=d['remote_status'],next_status_after=d['next_status_after'])
  if d['exit']==0 and d['remote_status'] in ['COMPLETE','ERROR','CANCELLED','CANCELED']:c.update(status='done' if d['remote_status']=='COMPLETE' else 'failed',finished_at=d['time'])
print(json.dumps(results))
