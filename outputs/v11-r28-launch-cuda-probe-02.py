import datetime,json,os,shutil,subprocess,time
from pathlib import Path
from autopilot_state import locked
from kaggle_claims import edit_claims,eligible_accounts
from lifemate.run_io import atomic_json,timestamp
from r11_cuda_probe import verify_bundle
from r11_rationalize import digest
out=Path('outputs/kaggle/v11-r5-cuda-probe-02');inventory=json.loads(Path('outputs/v11-r28-acc4-refresh-02/inventory.local.json').read_text())
assert inventory['gpu_inventory_idle'] and not inventory['unresolved']
assert datetime.datetime.now(datetime.timezone.utc)-datetime.datetime.fromisoformat(inventory['time'])<datetime.timedelta(minutes=10)
assert json.loads(Path('outputs/v11-r28-source-access-02/acc4-source-check.local.json').read_text())['downloaded_metadata_verified']
manifest=verify_bundle(out/'payload');assert manifest['reserved_gpu_hours']==0.5 and manifest['maximum_notebook_seconds']==900
pre=json.loads((out/'preflight.json').read_text());assert pre['notebook_sha256']==digest(out/'kernel/notebook.ipynb') and len(pre['layouts'])==4 and all(x['passed'] for x in pre['layouts'])
cpu=json.loads(Path('outputs/v11-r28-cuda-cpu2-02/cpu2-report.json').read_text());assert cpu['passed'] and [x['id'] for x in cpu['pairs']]==manifest['selected_ids']
assert all(cpu['requirements'][k].split('+')[0]==v for k,v in manifest['requirements'].items())
assert not json.loads(Path('outputs/train-state.json').read_text()).get('user_paused')
assert not (out/'kernel-push-attempted.json').exists()
owner=inventory['kernels'][0]['ref'].split('/')[0];kernel=owner+'/notebook-zaic26-'+out.name;dataset=owner+'/lifemate-'+out.name
assert kernel not in [x['ref'] for x in inventory['kernels']]
observations={'acc4':{'inventory_idle':True,'gpu_verified':True,'gpu_hours_remaining':inventory['remaining_gpu_hours']}}
with edit_claims() as claims:
 assert eligible_accounts(claims,'R',{'acc4':0.5},observations)==['acc4']
 assert not any(x['job']==out.name for x in claims['claims'])
 claims['claims'].append({'account':'acc4','session':'R','job':out.name,'kernel_slug':kernel,'status':'claimed','claimed_at':timestamp(),'expected_end':(datetime.datetime.now(datetime.timezone.utc)+datetime.timedelta(minutes=25)).isoformat(),'gpu_hours_estimate':0.5,'note':'Independent CUDA diagnostic only;900s notebook/600s worker,no saved candidate. CPU2/preflight4 pass; main metadata SHA downloaded verified; GPU inventory idle, sole historical UNKNOWN is CPU-only. Acc1/2/3 unresolved GPU excluded.'})
accounts=json.loads(Path('kaggle/accounts.local.json').read_text());folder=Path(accounts['acc4']).expanduser();env={**os.environ,'KAGGLE_CONFIG_DIR':str(folder),'KAGGLE_API_TOKEN':(folder/'access_token').read_text().strip()};cli=str(Path('~/.kaggle-venv/bin/kaggle').expanduser())
atomic_json(out/'upload/dataset-metadata.json',{'id':dataset,'title':'[Dataset]ZAIC26_'+out.name.replace('-','_'),'licenses':[{'name':'other'}]})
atomic_json(out/'kernel/kernel-metadata.json',{'id':kernel,'title':'[Notebook]ZAIC26_'+out.name.replace('-','_'),'code_file':'notebook.ipynb','language':'python','kernel_type':'notebook','is_private':True,'enable_gpu':True,'enable_internet':True,'dataset_sources':[dataset],'competition_sources':[],'kernel_sources':[manifest['model']['source']]})
def stage(name,args,timeout=100):
 assert not json.loads(Path('outputs/train-state.json').read_text()).get('user_paused')
 pth=out/(name+'-attempted.json');assert not pth.exists();atomic_json(pth,{'time':timestamp(),'account':'acc4','job':out.name})
 p=subprocess.run([cli,*args],env=env,capture_output=True,text=True,timeout=timeout)
 (out/(name+'.local.log')).write_text(p.stdout+p.stderr);atomic_json(out/(name+'-result.json'),{'time':timestamp(),'exit':p.returncode})
 print(json.dumps({'stage':name,'exit':p.returncode}),flush=True);return p
p=stage('dataset-create',['datasets','create','-p',str(out/'upload')]);assert p.returncode==0,'Inspect receipt; no blind retry'
for n in range(6):
 p=stage(f'dataset-status-{n+1:02d}',['datasets','status',dataset],55)
 if p.returncode==0 and p.stdout.strip().lower()=='ready':break
 if n<5:time.sleep(5)
else:raise RuntimeError('Dataset not ready; claim retained, no push')
p=stage('kernel-push',['kernels','push','-p',str(out/'kernel'),'--accelerator','NvidiaTeslaT4','--timeout','900'])
assert p.returncode==0 and 'version 1 successfully pushed' in p.stdout.lower(),'Inspect receipt; never blind retry'
nextstatus=(datetime.datetime.now(datetime.timezone.utc)+datetime.timedelta(minutes=15)).isoformat()
with edit_claims() as claims:
 c=next(x for x in claims['claims'] if x['job']==out.name and x['session']=='R');assert c['status']=='claimed';c.update(status='running',pushed_at=timestamp(),next_status_after=nextstatus)
shutil.copy2(out/'payload/cuda-probe.json',out/'cuda-probe.json')
atomic_json(out/'launch-receipt.json',{'time':timestamp(),'account':'acc4','job':out.name,'kernel':kernel,'dataset':dataset,'private':True,'next_status_after':nextstatus,'bundle_sha256':digest(out/'payload/cuda-probe.json'),'gpu_hours_estimate':0.5,'quality_claim':False})
payload=out/'payload';tar=out/'upload/bundle.tar.gz';size=sum(p.stat().st_size for p in payload.rglob('*') if p.is_file())+tar.stat().st_size
recovery={'dataset':dataset,'version':1,'kernel':kernel+'/1'}
atomic_json(out/'payload.DELETED.json',{'time':timestamp(),'session':'R','files_sha256':{str(p.relative_to(payload)):digest(p) for p in payload.rglob('*') if p.is_file()},'recovery':recovery})
atomic_json(Path(str(tar)+'.DELETED.json'),{'time':timestamp(),'session':'R','sha256':digest(tar),'bytes':tar.stat().st_size,'recovery':recovery})
shutil.rmtree(payload);tar.unlink()
with locked('outputs/cleanup/ledger.jsonl'):
 with Path('outputs/cleanup/ledger.jsonl').open('a') as f:f.write(json.dumps({'time':timestamp(),'session':'R','freed_gib':size/2**30,'df_after_gib':shutil.disk_usage('.').free/2**30,'items':[str(payload),str(tar)]})+'\n')
print(json.dumps({'account':'acc4','job':out.name,'status':'running','next_status_after':nextstatus}),flush=True)
