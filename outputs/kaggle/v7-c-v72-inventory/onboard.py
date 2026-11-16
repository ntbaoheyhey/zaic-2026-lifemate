import datetime,json,os,pathlib,subprocess,sys,time
from contextlib import contextmanager
R=pathlib.Path('/Users/bao/Documents/ChatGPT/zaic');W=R/'.worktrees/deploy';O=R/'outputs/kaggle/v7-c-v72-inventory';CLI=str(pathlib.Path('~/.kaggle-venv/bin/kaggle').expanduser());TZ=datetime.timezone(datetime.timedelta(hours=7))
def now():return datetime.datetime.now(TZ).isoformat(timespec='seconds')
def env_for(a):
 c=pathlib.Path(json.loads((R/'kaggle/accounts.local.json').read_text())[a]).expanduser();e=os.environ.copy();e['KAGGLE_CONFIG_DIR']=str(c);e['KAGGLE_API_TOKEN']=(c/'access_token').read_text().strip();return e
def run(a,args,tag,timeout=90):
 p=subprocess.run([CLI,*args],env=env_for(a),capture_output=True,text=True,timeout=timeout);x={'at':now(),'exit':p.returncode,'stdout':p.stdout,'stderr':p.stderr};(O/f'{a}-{tag}.local.json').write_text(json.dumps(x,indent=2)+'\n');return x
@contextmanager
def locked():
 lock=R/'outputs/handoff/kaggle-claims.lockdir';start=time.monotonic()
 while True:
  try:lock.mkdir();break
  except FileExistsError:
   try:
    if time.time()-lock.stat().st_mtime>600:
     lock.rmdir()
     with (W/'research/lifemate/HANDOFF-deploy.md').open('a') as f:f.write('\nĐã gỡ khóa kaggle-claims kẹt quá10phút lúc '+now()+'.\n')
     continue
   except FileNotFoundError:continue
   if time.monotonic()-start>=120:raise RuntimeError('claim lock wait exceeded120seconds')
   time.sleep(5)
 try:yield
 finally:lock.rmdir()
def save_claims(x):
 p=R/'outputs/handoff/kaggle-claims.json';x['updated_at']=now();t=p.with_name(p.name+f'.C.{os.getpid()}.tmp');t.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n');os.replace(t,p)
def empty_inventory(raw):
 try:return json.loads(raw)==[]
 except ValueError:return raw.strip() in ['No items.','No items','No kernels found']
def prepare(a,kind):
 job=f'v72-c-{a}-{kind}-smoke-01';folder=O/job;folder.mkdir(exist_ok=False);ds=folder/'empty-input';ds.mkdir()
 x=run(a,['kernels','init','-p',str(folder)],kind+'-init');assert x['exit']==0,'init failed, see local evidence'
 meta=json.loads((folder/'kernel-metadata.json').read_text());owner=meta['id'].split('/')[0];title=f'[Notebook]ZAIC26_{job}';slug='notebook-zaic26-'+job
 meta.update(id=owner+'/'+slug,title=title,code_file='smoke.ipynb',language='python',kernel_type='notebook',is_private='true',enable_gpu='true' if kind=='gpu' else 'false',enable_tpu='false',enable_internet='true' if kind=='gpu' else 'false')
 config={'purpose':'account-onboarding','account':a,'kind':kind,'max_run_seconds':300}
 first='import json, platform\nfrom pathlib import Path\nprepared = '+repr({'config':config})+'\nprint(platform.python_version())\n'
 second='import time\nstarted = time.monotonic()\nreport = dict(prepared["config"], python=platform.python_version())\n'
 if kind=='gpu':second+='import subprocess\nsmi = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"], capture_output=True, text=True, timeout=30, check=True)\nprint(smi.stdout)\nrows = [s for s in smi.stdout.strip().splitlines() if s]\nreport["gpus"] = rows\nreport["t4x2"] = len(rows) == 2 and all("T4" in s for s in rows)\nreport["elapsed_seconds"] = time.monotonic() - started\n(Path.cwd()/"account-health.json").write_text(json.dumps(report, indent=2)+"\\n")\nassert report["t4x2"], "Expected exactly two Tesla T4 GPUs"\n'
 else:second+='report["elapsed_seconds"] = time.monotonic() - started\n(Path.cwd()/"account-health.json").write_text(json.dumps(report, indent=2)+"\\n")\n'
 cells=[{'cell_type':'code','metadata':{'tags':['lifemate-preflight']} if i==0 else {},'execution_count':None,'outputs':[],'source':s.splitlines(keepends=True)} for i,s in enumerate([first,second])]
 (folder/'smoke.ipynb').write_text(json.dumps({'cells':cells,'metadata':{'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'}},'nbformat':4,'nbformat_minor':5},indent=2)+'\n');(folder/'kernel-metadata.json').write_text(json.dumps(meta,indent=2)+'\n')
 sys.path.insert(0,str(W/'scripts'));from kaggle_preflight import preflight
 pf=preflight(folder/'smoke.ipynb',ds);(folder/'preflight.json').write_text(json.dumps(pf,indent=2)+'\n');assert len(pf['layouts'])==4
 print(json.dumps({'account':a,'job':job,'prepared':True,'preflight4':'PASS','notebook_sha256':pf['notebook_sha256']}))
 return folder
if __name__=='__main__':
 if sys.argv[1]=='prepare':prepare(sys.argv[2],sys.argv[3])
 elif sys.argv[1]=='claim-cpu':
  with locked():
   x=json.loads((R/'outputs/handoff/kaggle-claims.json').read_text());claims=x['claims'];busy=[c for c in claims if c.get('status') in ['claimed','running','unavailable']]
   for a in ['acc6','acc7']:
    if any(c['account']==a for c in busy):print(a,'occupied; C will not duplicate');continue
    assert sum(c.get('session')=='C' and c.get('status') in ['claimed','running'] for c in claims)<3
    inv=run(a,['kernels','list','--mine','--page-size','200','--sort-by','dateRun','--format','json'],'before-claim-inventory');assert inv['exit']==0 and empty_inventory(inv['stdout']),'not empty; inspect inventory before claiming'
    quota=run(a,['quota','--format','json'],'before-claim-quota');assert quota['exit']==0;gpu=next(q for q in json.loads(quota['stdout']) if q['resource']=='GPU');remaining=float(gpu['remaining'].rstrip('h'));assert remaining>=3.1
    folder=O/f'v72-c-{a}-cpu-smoke-01';meta=json.loads((folder/'kernel-metadata.json').read_text());stamp=now();claims.append({'account':a,'session':'C','job':folder.name,'kernel_slug':meta['id'],'status':'claimed','claimed_at':stamp,'expected_end':(datetime.datetime.now(TZ)+datetime.timedelta(minutes=10)).isoformat(timespec='seconds'),'gpu_hours_estimate':0.0,'quota_remaining_at_claim':remaining,'note':'v7.2 onboarding once: CPU smoke before GPU smoke; account unverified until GPU T4x2 succeeds. Private; no data or model.'});save_claims(x);print(a,'CPU claimed')
