import concurrent.futures,json,os,re,subprocess
from pathlib import Path
from lifemate.run_io import atomic_json,timestamp
from r11_rationalize import digest
inv=Path('outputs/v11-r3-expansion-inventory-06');accounts=json.loads(Path('kaggle/accounts.local.json').read_text());cli=str(Path('~/.kaggle-venv/bin/kaggle').expanduser());manifest=json.loads(Path('outputs/kaggle/v11-r3-expand-part0-01/payload/generation.json').read_text())
def envfor(a):
 d=Path(accounts[a]).expanduser();return {**os.environ,'KAGGLE_CONFIG_DIR':str(d),'KAGGLE_API_TOKEN':(d/'access_token').read_text().strip()}
def download(a):
 out=inv/(a+'-source-check');assert not out.exists();p=subprocess.run([cli,'kernels','output',manifest['model']['source'],'-p',str(out),'--file-pattern','(^|/)(run.json|download-manifest.json)$'],env=envfor(a),text=True,capture_output=True,timeout=55)
 success=p.returncode==0 and any(digest(f)==manifest['model']['run_sha256'] for f in out.rglob('run.json')) and any(digest(f)==manifest['model']['download_sha256'] for f in out.rglob('download-manifest.json'))
 atomic_json(inv/(a+'-source-check.local.json'),{'time':timestamp(),'exit':p.returncode,'downloaded_metadata_verified':success,'files':{str(f.relative_to(out)):digest(f) for f in out.rglob('*') if f.is_file()}});return {'account':a,'source_verified':success}
def status(row):
 p=subprocess.run([cli,'kernels','status',row['ref']],env=envfor('acc7'),capture_output=True,text=True,timeout=45);m=re.search(r'\b(COMPLETE|ERROR|CANCELLED|CANCELED|RUNNING|QUEUED)\b',p.stdout.upper());return {'ref':row['ref'],'exit':p.returncode,'status':m.group(1) if m else 'UNKNOWN','raw':p.stdout.strip(),'time':timestamp()}
def check7():
 rows=json.loads((inv/'acc7.local.json').read_text())['kernels']['value']
 with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool: rows=list(pool.map(status,rows))
 atomic_json(inv/'acc7-statuses.local.json',{'time':timestamp(),'account':'acc7','statuses':rows});return {'account':'acc7','idle':all(r['exit']==0 and r['status'] in ['COMPLETE','ERROR','CANCELLED','CANCELED'] for r in rows),'kernels':len(rows)}
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
 futures=[pool.submit(download,a) for a in ['acc8','acc6','acc7']]+[pool.submit(check7)]
 for f in futures:print(json.dumps(f.result()),flush=True)
