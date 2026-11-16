import concurrent.futures,json,os,re,subprocess
from pathlib import Path
from lifemate.run_io import atomic_json,timestamp
inventory=Path('outputs/v11-r3-expansion-inventory-06');accounts=json.loads(Path('kaggle/accounts.local.json').read_text());cli=str(Path('~/.kaggle-venv/bin/kaggle').expanduser())
selected=['acc8','acc6','acc5'];entries=[]
for account in selected:
 d=json.loads((inventory/(account+'.local.json')).read_text());folder=Path(accounts[account]).expanduser();env={**os.environ,'KAGGLE_CONFIG_DIR':str(folder),'KAGGLE_API_TOKEN':(folder/'access_token').read_text().strip()}
 for row in d['kernels']['value']:entries.append((account,row,env))
def check(entry):
 account,row,env=entry
 if row['ref'].endswith('/notebook-zaic26-v11-r3-expand-smoke-04'):
  p=Path('outputs/kaggle/v11-r3-expand-smoke-04/status-01.json');prior=json.loads(p.read_text());assert prior['exit']==0 and 'COMPLETE' in prior['result'];return account,{'ref':row['ref'],'exit':0,'status':'COMPLETE','time':prior['time'],'terminal_evidence_reused':str(p),'lastRunTime':row['lastRunTime']}
 p=subprocess.run([cli,'kernels','status',row['ref']],env=env,capture_output=True,text=True,timeout=45);m=re.search(r'\b(COMPLETE|ERROR|CANCELLED|RUNNING|QUEUED)\b',p.stdout.upper());return account,{'ref':row['ref'],'exit':p.returncode,'status':m.group(1) if m else 'UNKNOWN','time':timestamp(),'lastRunTime':row['lastRunTime']}
results={k:[] for k in selected}
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
 for account,entry in pool.map(check,entries):results[account].append(entry)
for account,rows in results.items():
 p=inventory/(account+'-statuses.local.json');assert not p.exists();atomic_json(p,{'time':timestamp(),'account':account,'statuses':rows});print(json.dumps({'account':account,'kernels':len(rows),'idle':all(r['exit']==0 and r['status'] in ['COMPLETE','ERROR','CANCELLED'] for r in rows),'other':[r for r in rows if r['status'] not in ['COMPLETE','ERROR','CANCELLED']]}),flush=True)
