import concurrent.futures,json,os,re,subprocess
from pathlib import Path
from lifemate.run_io import timestamp
out=Path('outputs/v11-r28-cuda-inventory-01');out.mkdir(exist_ok=False)
accounts=json.loads(Path('kaggle/accounts.local.json').read_text());cli=str(Path('~/.kaggle-venv/bin/kaggle').expanduser())
def check(alias):
 folder=Path(accounts[alias]).expanduser();env={**os.environ,'KAGGLE_CONFIG_DIR':str(folder),'KAGGLE_API_TOKEN':(folder/'access_token').read_text().strip()}
 d={'account':alias,'time':timestamp()}
 def run(args):
  p=subprocess.run([cli,*args],env=env,capture_output=True,text=True,timeout=50)
  return p
 for key,args in [('quota',['quota','--format','json']),('kernels',['kernels','list','--mine','--page-size','200','--sort-by','dateRun','--format','json']),('source',['kernels','files','gianghuongtruong/notebook-zaic26-v8-r-main-merge-fp16-02/1','--page-size','200','--format','json'])]:
  p=run(args);d[key]={'exit':p.returncode,'value':json.loads(p.stdout) if p.returncode==0 else None}
 d['statuses']=[]
 if d['kernels']['exit']==0:
  for row in d['kernels']['value']:
   p=run(['kernels','status',row['ref']]);m=re.search(r'KernelWorkerStatus\.(\w+)',p.stdout)
   d['statuses'].append({'ref':row['ref'],'exit':p.returncode,'status':m.group(1).upper() if m else 'UNKNOWN','time':timestamp()})
 path=out/(alias+'.local.json');path.write_text(json.dumps(d,indent=2));path.chmod(0o600)
 remaining=next((q['remaining'] for q in (d['quota']['value'] or []) if q['resource']=='GPU'),None)
 print(json.dumps({'account':alias,'remaining':remaining,'source_exit':d['source']['exit'],'idle':all(x['exit']==0 and x['status'] in ['COMPLETE','ERROR','CANCELED','CANCELLED'] for x in d['statuses'])}),flush=True)
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool: list(pool.map(check,['acc1','acc2','acc3','acc4']))
