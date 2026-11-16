import concurrent.futures,json,os,subprocess
from pathlib import Path
from lifemate.run_io import atomic_json,timestamp
from r11_rationalize import digest
inv=Path('outputs/v11-r28-source-access-02');inv.mkdir(exist_ok=False)
accounts=json.loads(Path('kaggle/accounts.local.json').read_text());cli=str(Path('~/.kaggle-venv/bin/kaggle').expanduser())
manifest=json.loads(Path('outputs/kaggle/v11-r5-cuda-probe-02/payload/cuda-probe.json').read_text())
def envfor(a):
 d=Path(accounts[a]).expanduser();return {**os.environ,'KAGGLE_CONFIG_DIR':str(d),'KAGGLE_API_TOKEN':(d/'access_token').read_text().strip()}
def source():
 out=inv/'acc4-source';p=subprocess.run([cli,'kernels','output',manifest['model']['source'],'-p',str(out),'--file-pattern','(^|/)(run.json|download-manifest.json)$'],env=envfor('acc4'),text=True,capture_output=True,timeout=55)
 success=p.returncode==0 and any(digest(f)==manifest['model']['run_sha256'] for f in out.rglob('run.json')) and any(digest(f)==manifest['model']['download_sha256'] for f in out.rglob('download-manifest.json'))
 atomic_json(inv/'acc4-source-check.local.json',{'time':timestamp(),'exit':p.returncode,'downloaded_metadata_verified':success,'files':{str(f.relative_to(out)):digest(f) for f in out.rglob('*') if f.is_file()}})
 return {'account':'acc4','source_verified':success}
def metadata(a):
 d=json.loads(Path(f'outputs/v11-r28-cuda-inventory-01/{a}.local.json').read_text());unknown=[r for r in d['statuses'] if r['exit'] and r['ref']];rows=[]
 for i,r in enumerate(unknown):
  out=inv/f'{a}-historical-{i:02d}';out.mkdir();p=subprocess.run([cli,'kernels','pull',r['ref'],'-m','-p',str(out)],env=envfor(a),capture_output=True,text=True,timeout=50)
  (out/'pull.local.log').write_text(p.stdout+p.stderr);m=json.loads((out/'kernel-metadata.json').read_text()) if (out/'kernel-metadata.json').exists() else {}
  rows.append({'ref':r['ref'],'exit':p.returncode,'gpu':m.get('enable_gpu'),'tpu':m.get('enable_tpu'),'time':timestamp()})
 atomic_json(inv/f'{a}-historical-summary.local.json',{'time':timestamp(),'account':a,'entries':rows});return {'account':a,'unknown_gpu':sum(r['gpu'] is not False for r in rows)}
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
 for f in [pool.submit(source),pool.submit(metadata,'acc2'),pool.submit(metadata,'acc3')]: print(json.dumps(f.result()),flush=True)
