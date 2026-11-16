import concurrent.futures, datetime, json, os, re, shutil, subprocess
from pathlib import Path
from kaggle_claims import edit_claims
from lifemate.run_io import atomic_json,timestamp
from r11_generate_cuda import verify_bundle
from r11_rationalize import digest
job='v11-r3-expand-smoke-04'; account='acc8'; out=Path('outputs/kaggle')/job
assert not (out/'kernel-push-attempted.json').exists()
manifest,tasks,_=verify_bundle(out/'payload')
assert manifest['job']==job and manifest['tasks']==8
cpu=json.loads(Path('outputs/v11-r3-generation-cpu2-05/out/cpu2-report.json').read_text())
assert cpu['passed'] and len(cpu['samples'])==2 and cpu['bundle_sha256']==digest(out/'payload/generation.json')
pre=json.loads((out/'preflight.json').read_text());assert len(pre['layouts'])==4 and all(x['passed'] for x in pre['layouts']) and pre['notebook_sha256']==digest(out/'kernel/notebook.ipynb')
inventory=Path('outputs/v11-r3-expansion-inventory-05')
obs=json.loads((inventory/'acc8.local.json').read_text())
assert all(obs[k]['exit']==0 for k in ('quota','source','kernels'))
remaining=float(next(q['remaining'] for q in obs['quota']['value'] if q['resource']=='GPU')[:-1]); assert remaining>=3.5
folder=Path(json.loads(Path('kaggle/accounts.local.json').read_text())[account]).expanduser()
env={**os.environ,'KAGGLE_CONFIG_DIR':str(folder),'KAGGLE_API_TOKEN':(folder/'access_token').read_text().strip()}
cli=str(Path('~/.kaggle-venv/bin/kaggle').expanduser())
def status(row):
 p=subprocess.run([cli,'kernels','status',row['ref']],env=env,capture_output=True,text=True,timeout=45)
 m=re.search(r'has status [\"\']?([A-Za-z]+)',p.stdout)
 return {'ref':row['ref'],'exit':p.returncode,'status':m.group(1).upper() if m else 'UNKNOWN'}
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool: statuses=list(pool.map(status,obs['kernels']['value']))
atomic_json(inventory/'acc8-statuses.local.json',{'time':timestamp(),'account':account,'statuses':statuses})
assert all(s['exit']==0 and s['status'] in ('COMPLETE','ERROR','CANCELLED') for s in statuses), statuses
owner=obs['kernels']['value'][0]['ref'].split('/')[0]
dataset=owner+'/lifemate-'+job; kernel=owner+'/notebook-zaic26-'+job
atomic_json(out/'upload/dataset-metadata.json',{'id':dataset,'title':'[Dataset]ZAIC26_'+job.replace('-','_'),'licenses':[{'name':'other'}]})
atomic_json(out/'kernel/kernel-metadata.json',{'id':kernel,'title':'[Notebook]ZAIC26_'+job.replace('-','_'),'code_file':'notebook.ipynb','language':'python','kernel_type':'notebook','is_private':True,'enable_gpu':True,'enable_internet':True,'dataset_sources':[dataset],'competition_sources':[],'kernel_sources':[manifest['model']['source']]})
with edit_claims() as d:
 assert not any(c['account']==account and c['status'] in ('claimed','running','unavailable') for c in d['claims'])
 assert len([c for c in d['claims'] if c.get('session')=='R' and c['status'] in ('claimed','running')])<4
 d['claims'].append({'account':account,'session':'R','job':job,'kernel_slug':kernel,'status':'claimed','claimed_at':timestamp(),'expected_end':(datetime.datetime.now(datetime.timezone.utc)+datetime.timedelta(minutes=30)).isoformat(),'gpu_hours_estimate':0.5,'note':'Fresh quota27h/highest pool;all8owned kernels terminal;source access,exact CPU2,preflight4 verified;warmup smoke only.'})
for name,args in [('dataset-create',['datasets','create','-p',str(out/'upload'),'-u']),('dataset-status',['datasets','status',dataset]),('kernel-push',['kernels','push','-p',str(out/'kernel'),'--accelerator','NvidiaTeslaT4','--timeout','1500'])]:
 atomic_json(out/(name+'-attempted.json'),{'time':timestamp(),'job':job})
 p=subprocess.run([cli,*args],env=env,capture_output=True,text=True,timeout=120)
 (out/(name+'.local.log')).write_text(p.stdout+p.stderr)
 atomic_json(out/(name+'-result.json'),{'time':timestamp(),'exit':p.returncode})
 if p.returncode:
  print(json.dumps({'step':name,'exit':p.returncode,'action':'Inspect saved log;never blind retry'}),flush=True);raise SystemExit(1)
 print(json.dumps({'step':name,'exit':0}),flush=True)
 if name=='kernel-push':assert 'version 1 successfully pushed' in p.stdout.lower()
with edit_claims() as d:
 c=next(c for c in d['claims'] if c['job']==job and c['session']=='R');c.update(status='running',pushed_at=timestamp(),next_status_after=(datetime.datetime.now(datetime.timezone.utc)+datetime.timedelta(minutes=15)).isoformat())
for name in ('generation.json','tasks.jsonl'):shutil.copy2(out/'payload'/name,out/name)
atomic_json(out/'launch-receipt.json',{'time':timestamp(),'account':account,'kernel':kernel,'dataset':dataset,'private':True,'next_status_after':c['next_status_after'],'bundle_sha256':cpu['bundle_sha256']})
print(json.dumps({'job':job,'status':'running','next_status_after':c['next_status_after']}),flush=True)
