import concurrent.futures,json,os,subprocess
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
base=Path('outputs/v11-p/p3-accounts-readiness-02');base.mkdir()
accounts=json.loads(Path('kaggle/accounts.local.json').read_text())
claims=json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())
busy={c['account'] for c in claims['claims'] if c.get('status') in {'claimed','running','unavailable'}}
cli=str(Path('~/.kaggle-venv/bin/kaggle').expanduser())
def read(account):
 folder=Path(accounts[account]).expanduser();env={**os.environ,'KAGGLE_CONFIG_DIR':str(folder),'KAGGLE_API_TOKEN':(folder/'access_token').read_text().strip()}
 result={'account':account,'checked_at':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),'claimed':False,'requests':{}}
 for name,args in [('quota',['quota','--format','json']),('inventory',['kernels','list','--mine','--page-size','200','--format','json'])]:
  try:
   proc=subprocess.run([cli,*args],env=env,text=True,capture_output=True,timeout=45)
   item={'exit_code':proc.returncode}
   if proc.returncode==0:item['data']=json.loads(proc.stdout)
   else:item['error']='CLI error; no quota/access/idle assumed'
  except Exception as exc:item={'error':type(exc).__name__}
  result['requests'][name]=item
 with (base/(account+'.json')).open('x') as f:json.dump(result,f,ensure_ascii=False,indent=2)
 return {'account':account,'quota':result['requests']['quota'].get('data'),'inventory_returncode':result['requests']['inventory'].get('exit_code'),'inventory_items':len(result['requests']['inventory'].get('data',[]))}
with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
 for r in pool.map(read,sorted(set(accounts)-busy)):print(json.dumps(r),flush=True)
