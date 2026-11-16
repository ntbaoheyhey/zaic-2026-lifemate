"""Read quota, own inventory and exact private main-source access; redact console."""
import concurrent.futures,json,os,subprocess
from pathlib import Path
from lifemate.run_io import timestamp
accounts=json.loads(Path('kaggle/accounts.local.json').read_text())
out=Path('outputs/v11-r3-expansion-inventory-01');assert not out.exists();out.mkdir()
cli=str(Path('~/.kaggle-venv/bin/kaggle').expanduser())
source='gianghuongtruong/notebook-zaic26-v8-r-main-merge-fp16-02/1'
def check(item):
 alias,directory=item;folder=Path(directory).expanduser();token=folder/'access_token'
 result={'account':alias,'time':timestamp(),'token_present':token.is_file()}
 if token.is_file():
  env={**os.environ,'KAGGLE_CONFIG_DIR':str(folder),'KAGGLE_API_TOKEN':token.read_text().strip()}
  for key,args in [('quota',['quota','--format','json']),('kernels',['kernels','list','--mine','--page-size','200','--sort-by','dateRun','--format','json']),('source',['kernels','files',source,'--page-size','200','--format','json'])]:
   try:
    p=subprocess.run([cli,*args],env=env,text=True,capture_output=True,timeout=50)
    entry={'exit':p.returncode}
    if p.returncode==0:entry['value']=json.loads(p.stdout)
    else:entry['error']='CLI failure, no success/access assumed'
   except Exception as e:entry={'exit':124,'error':type(e).__name__}
   result[key]=entry
 path=out/(alias+'.local.json')
 with path.open('x') as f:json.dump(result,f,indent=2)
 path.chmod(0o600)
 return {'account':alias,**{k:v['exit'] for k,v in result.items() if isinstance(v,dict)}}
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
 for result in pool.map(check,sorted(accounts.items())):print(json.dumps(result),flush=True)
