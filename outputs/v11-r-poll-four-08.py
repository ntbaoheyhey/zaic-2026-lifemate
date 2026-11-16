import concurrent.futures,datetime,json,os,re,subprocess
from pathlib import Path
from kaggle_claims import edit_claims
from lifemate.run_io import atomic_json,timestamp
now=datetime.datetime.now(datetime.timezone.utc);accounts=json.loads(Path('kaggle/accounts.local.json').read_text());claims=json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())
selected=[c for c in claims['claims'] if c['session']=='R' and c['status']=='running' and c['job'].startswith(('v11-r3-expand-part','v11-r5-cuda-probe'))]
assert len(selected)==4 and all(now>=datetime.datetime.fromisoformat(c['next_status_after']) for c in selected),'No early network status checks'
def poll(c):
 out=Path('outputs/kaggle')/c['job'];number='01' if 'cuda-probe' in c['job'] else '08';path=out/f'status-{number}.json';assert not path.exists()
 folder=Path(accounts[c['account']]).expanduser();env={**os.environ,'KAGGLE_CONFIG_DIR':str(folder),'KAGGLE_API_TOKEN':(folder/'access_token').read_text().strip()}
 p=subprocess.run([str(Path('~/.kaggle-venv/bin/kaggle').expanduser()),'kernels','status',c['kernel_slug']],env=env,capture_output=True,text=True,timeout=55)
 raw=p.stdout+p.stderr;(out/f'status-{number}.local.log').write_text(raw);m=re.search(r'KernelWorkerStatus\.(\w+)',raw)
 d={'time':timestamp(),'job':c['job'],'account':c['account'],'exit':p.returncode,'remote_status':m.group(1).upper() if m else 'UNPARSED','next_status_after':(datetime.datetime.now(datetime.timezone.utc)+datetime.timedelta(minutes=15)).isoformat()};atomic_json(path,d);return d
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:results=list(pool.map(poll,selected))
with edit_claims() as document:
 for d in results:
  c=next(c for c in document['claims'] if c['job']==d['job'] and c['session']=='R');c.update(last_status_at=d['time'],last_remote_status=d['remote_status'],next_status_after=d['next_status_after'])
  if d['exit']==0 and d['remote_status'] in ['COMPLETE','ERROR','CANCELLED','CANCELED','CANCEL_ACKNOWLEDGED']:c.update(status='done' if d['remote_status']=='COMPLETE' else 'failed',finished_at=d['time'])
print(json.dumps(results))
