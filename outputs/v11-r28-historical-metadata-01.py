import concurrent.futures,json,os,subprocess
from pathlib import Path
from lifemate.run_io import atomic_json,timestamp
inv=Path('outputs/v11-r28-cuda-inventory-01');accounts=json.loads(Path('kaggle/accounts.local.json').read_text());cli=str(Path('~/.kaggle-venv/bin/kaggle').expanduser())
def check(alias):
 d=json.loads((inv/(alias+'.local.json')).read_text())
 unknown=[r for r in d['statuses'] if r['exit'] and r['ref']]
 folder=Path(accounts[alias]).expanduser();env={**os.environ,'KAGGLE_CONFIG_DIR':str(folder),'KAGGLE_API_TOKEN':(folder/'access_token').read_text().strip()}
 results=[]
 for index,r in enumerate(unknown):
  output=inv/(alias+f'-historical-{index:02d}');output.mkdir()
  p=subprocess.run([cli,'kernels','pull',r['ref'],'-m','-p',str(output)],env=env,capture_output=True,text=True,timeout=50)
  (output/'pull.local.log').write_text(p.stdout+p.stderr)
  meta=output/'kernel-metadata.json';m=json.loads(meta.read_text()) if meta.exists() else {}
  results.append({'ref':r['ref'],'exit':p.returncode,'time':timestamp(),'metadata':{k:m.get(k) for k in ['id','enable_gpu','enable_tpu','is_private','kernel_type','code_file']}})
 atomic_json(inv/(alias+'-historical-summary.local.json'),{'time':timestamp(),'account':alias,'entries':results})
 print(json.dumps({'account':alias,'entries':results}),flush=True)
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:list(pool.map(check,['acc1','acc4']))
