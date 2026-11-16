import concurrent.futures,datetime,json,os,re,subprocess
from pathlib import Path
from lifemate.run_io import atomic_json,timestamp
old=json.loads(Path('outputs/v11-r28-cuda-inventory-01/acc4.local.json').read_text())
latest=max(datetime.datetime.fromisoformat(x['time']) for x in old['statuses'])
assert datetime.datetime.now(datetime.timezone.utc)>=latest+datetime.timedelta(minutes=15), 'Do not query status early'
out=Path('outputs/v11-r28-acc4-refresh-02');out.mkdir(exist_ok=False)
accounts=json.loads(Path('kaggle/accounts.local.json').read_text());folder=Path(accounts['acc4']).expanduser();env={**os.environ,'KAGGLE_CONFIG_DIR':str(folder),'KAGGLE_API_TOKEN':(folder/'access_token').read_text().strip()};cli=str(Path('~/.kaggle-venv/bin/kaggle').expanduser())
def call(args):return subprocess.run([cli,*args],env=env,capture_output=True,text=True,timeout=50)
d={'account':'acc4','time':timestamp()}
for name,args in [('quota',['quota','--format','json']),('kernels',['kernels','list','--mine','--page-size','200','--sort-by','dateRun','--format','json'])]:
 p=call(args);assert p.returncode==0;d[name]=json.loads(p.stdout)
assert len(d['kernels'])<200, 'Need remaining inventory pages'
def status(row):
 assert row['ref'];p=call(['kernels','status',row['ref']]);m=re.search(r'KernelWorkerStatus\.(\w+)',p.stdout)
 return {'ref':row['ref'],'exit':p.returncode,'status':m.group(1) if m else 'UNKNOWN','raw':p.stdout+p.stderr,'time':timestamp()}
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:d['statuses']=list(pool.map(status,d['kernels']))
known=json.loads(Path('outputs/v11-r28-cuda-inventory-01/acc4-historical-summary.local.json').read_text())
cpu={x['ref'] for x in known['entries'] if x['exit']==0 and x['metadata']['enable_gpu'] is False and x['metadata']['enable_tpu'] is False}
terminal={'COMPLETE','ERROR','CANCELLED','CANCELED','CANCEL_ACKNOWLEDGED'}
d['unresolved']=[x['ref'] for x in d['statuses'] if not (x['exit']==0 and x['status'] in terminal) and x['ref'] not in cpu]
d['cpu_only_unknown']=[x['ref'] for x in d['statuses'] if x['exit'] and x['ref'] in cpu]
d['gpu_inventory_idle']=not d['unresolved'];d['remaining_gpu_hours']=float(next(x['remaining'][:-1] for x in d['quota'] if x['resource']=='GPU'))
atomic_json(out/'inventory.local.json',d)
print(json.dumps({k:d[k] for k in ['time','gpu_inventory_idle','remaining_gpu_hours','unresolved','cpu_only_unknown']}),flush=True)
