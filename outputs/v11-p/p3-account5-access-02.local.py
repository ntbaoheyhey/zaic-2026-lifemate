import concurrent.futures,hashlib,json,os,re,subprocess,time
from pathlib import Path
from datetime import datetime,timezone
base=Path('outputs/v11-p/p3-accounts-readiness-02');cli=str(Path('~/.kaggle-venv/bin/kaggle').expanduser())
a='acc5';folder=Path(json.loads(Path('kaggle/accounts.local.json').read_text())[a]).expanduser();env={**os.environ,'KAGGLE_CONFIG_DIR':str(folder),'KAGGLE_API_TOKEN':(folder/'access_token').read_text().strip()}
now=lambda:datetime.now(timezone.utc).isoformat()
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def call(args):return subprocess.run([cli,*args],env=env,text=True,capture_output=True,timeout=45)
def inventory():
 rows=[]
 for page in range(1,6):
  p=call(['kernels','list','--mine','--page-size','100','--page',str(page),'--sort-by','dateRun','--format','json']);assert p.returncode==0,'Inventory failure'
  page_rows=json.loads(p.stdout)
  assert not set(x['ref'] for x in rows)&set(x['ref'] for x in page_rows),'Pagination overlap'
  rows+=page_rows
  if len(page_rows)<100:break
 else:raise RuntimeError('Inventory pagination incomplete')
 with (base/'acc5-full-inventory.json').open('x') as f:json.dump({'time':now(),'account':a,'rows':rows},f,indent=2)
 def check(row):
  try:
   if row['ref']=='thanhthanh0217/aic25-audioasr-shard-08-of-10':
    old=json.loads((base/'acc5-old-unknown-status.json').read_text());assert old['exit']==0 and 'KernelWorkerStatus.CANCEL_ACKNOWLEDGED' in old['status_output'];return {'ref':row['ref'],'exit':0,'status':'CANCEL_ACKNOWLEDGED','time':old['time'],'lastRunTime':row.get('lastRunTime'),'evidence_reused':'acc5-old-unknown-status.json'}
   p=call(['kernels','status',row['ref']]);m=re.search(r'\b(COMPLETE|ERROR|CANCELLED|CANCELED|RUNNING|QUEUED|CANCEL_ACKNOWLEDGED)\b',p.stdout.upper());status=m.group(1) if m else 'UNKNOWN'
   return {'ref':row['ref'],'exit':p.returncode,'status':status,'time':now(),'lastRunTime':row.get('lastRunTime')}
  except Exception as e:return {'ref':row['ref'],'status':'UNKNOWN','error':type(e).__name__,'time':now()}
 with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:checked=list(pool.map(check,rows))
 result={'time':now(),'account':a,'statuses':checked,'idle':all(x['status'] in ['COMPLETE','ERROR','CANCELLED','CANCELED','CANCEL_ACKNOWLEDGED'] for x in checked)}
 with (base/'acc5-statuses.json').open('x') as f:json.dump(result,f,indent=2)
 return {'account':a,'kind':'inventory','items':len(rows),'idle':result['idle'],'nonterminal':sum(x['status'] not in ['COMPLETE','ERROR','CANCELLED','CANCELED','CANCEL_ACKNOWLEDGED'] for x in checked)}
def download(source):
 name,ref,pattern,prior=source;out=base/('acc5-source-'+name);assert not out.exists()
 p=call(['kernels','output',ref,'-p',str(out),'--file-pattern',pattern,'--page-size','200','-q'])
 expected={str(q.relative_to(prior)):sha(q) for q in prior.rglob('*.json')};actual={str(q.relative_to(out)):sha(q) for q in out.rglob('*.json')}
 result={'account':a,'source':ref,'kind':name,'time':now(),'exit':p.returncode,'expected':expected,'actual':actual,'verified':p.returncode==0 and expected==actual and bool(expected)}
 with (base/('acc5-'+name+'-metadata-check.json')).open('x') as f:json.dump(result,f,indent=2)
 return {k:result[k] for k in ['account','kind','verified']}
prior=Path('outputs/v11-p/source-metadata-acc8-01')
sources=[('llm','gianghuongtruong/notebook-zaic26-v8-r-main-merge-fp16-02/1',r'merged-llm-fp16/(run|download-manifest)\.json$',prior/'llm'),('asr','thanhthanh0217/notebook-zaic26-v7-b-asr2-epoch-01',r'asr-lora-result/(run|summary)\.json$',prior/'asr')]
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
 futures=[pool.submit(inventory),*(pool.submit(download,s) for s in sources)]
 for f in concurrent.futures.as_completed(futures):print(json.dumps(f.result()),flush=True)
