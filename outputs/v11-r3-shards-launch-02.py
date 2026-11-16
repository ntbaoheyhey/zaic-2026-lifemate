"""One-shot launch of already gated generation shards; never retry a GPU push."""
import datetime,json,os,shutil,subprocess,time
from pathlib import Path
from kaggle_claims import edit_claims,eligible_accounts
from lifemate.run_io import atomic_json,timestamp
from r11_generate_cuda import verify_bundle
from r11_rationalize import digest
from autopilot_state import locked
inventory=Path('outputs/v11-r3-expansion-inventory-06');accounts=json.loads(Path('kaggle/accounts.local.json').read_text());cli=str(Path('~/.kaggle-venv/bin/kaggle').expanduser());gate=Path('outputs/v11-r3-smoke04-expansion-gate-result-01.json');assert json.loads(gate.read_text())['gate_pass']
smoke=json.loads(Path('outputs/kaggle/v11-r3-expand-smoke-04/generation.json').read_text());observations={};metadata={}
for alias in ['acc8','acc6','acc7']:
 d=json.loads((inventory/(alias+'.local.json')).read_text());s=json.loads((inventory/(alias+'-statuses.local.json')).read_text());access=json.loads((inventory/(alias+'-source-check.local.json')).read_text())
 assert datetime.datetime.now(datetime.timezone.utc)-datetime.datetime.fromisoformat(d['time'])<datetime.timedelta(minutes=10)
 assert all(d[k]['exit']==0 for k in ['quota','kernels','source']) and access['downloaded_metadata_verified']
 assert all(x['exit']==0 and x['status'] in ['COMPLETE','ERROR','CANCELLED','CANCELED'] for x in s['statuses'])
 remaining=float(next(q['remaining'] for q in d['quota']['value'] if q['resource']=='GPU')[:-1]);observations[alias]={'gpu_hours_remaining':remaining,'gpu_verified':True,'inventory_idle':True};metadata[alias]=d
staged=[]
for part in range(3):
 out=Path('outputs/kaggle')/f'v11-r3-expand-part{part}-01';assert not (out/'kernel-push-attempted.json').exists()
 manifest,tasks,_=verify_bundle(out/'payload');assert manifest['tasks']==1212 and len(manifest['ids'])==303 and manifest['wall_seconds']==37800
 assert manifest['runtime_profile']==smoke['runtime_profile'] and manifest['model']==smoke['model'] and manifest['requirements']==smoke['requirements']
 for p,h in smoke['files_sha256'].items():
  if p.startswith(('scripts/','src/')) and p != 'scripts/r11_mlx_backward_probe.py':assert manifest['files_sha256'][p]==h,(part,p)
 cpu=json.loads(Path(f'outputs/v11-r3-part{part}-cpu2-01/cpu2-report.json').read_text());assert cpu['passed'] and len(cpu['samples'])==2 and cpu['bundle_sha256']==digest(out/'payload/generation.json')
 pre=json.loads((out/'preflight.json').read_text());assert len(pre['layouts'])==4 and all(x['passed'] for x in pre['layouts']) and pre['notebook_sha256']==digest(out/'kernel/notebook.ipynb')
 assert (out/'upload/bundle.tar.gz').is_file();staged.append((out,manifest,cpu))
 # Sole source delta is R7 Mac-only probe;not imported by generation dependency graph. CPU2/preflight already validated exact shard bytes.
assert not json.loads(Path('outputs/train-state.json').read_text()).get('user_paused')
assignments=[]
with edit_claims() as claims:
 for out,manifest,cpu in staged:
  options=eligible_accounts(claims,'R',{a:11.0 for a in observations},observations);assert options
  alias=options[0];owner=metadata[alias]['kernels']['value'][0]['ref'].split('/')[0];dataset=owner+'/lifemate-'+out.name;kernel=owner+'/notebook-zaic26-'+out.name
  assert kernel not in [r['ref'] for r in metadata[alias]['kernels']['value']]
  claims['claims'].append({'account':alias,'session':'R','job':out.name,'kernel_slug':kernel,'status':'claimed','claimed_at':timestamp(),'expected_end':(datetime.datetime.now(datetime.timezone.utc)+datetime.timedelta(hours=11)).isoformat(),'gpu_hours_estimate':11.0,'note':'R3 TRAIN generation only;smoke04gatePASS;CPU2/preflight4 matched;private source metadata downloaded/hashverified;idle fresh;11h+3h reserve. acc5 unknown old status excluded.'})
  assignments.append((alias,out,manifest,cpu,dataset,kernel))
for alias,out,manifest,cpu,dataset,kernel in assignments:
 assert not json.loads(Path('outputs/train-state.json').read_text()).get('user_paused')
 folder=Path(accounts[alias]).expanduser();env={**os.environ,'KAGGLE_CONFIG_DIR':str(folder),'KAGGLE_API_TOKEN':(folder/'access_token').read_text().strip()}
 atomic_json(out/'upload/dataset-metadata.json',{'id':dataset,'title':'[Dataset]ZAIC26_'+out.name.replace('-','_'),'licenses':[{'name':'other'}]})
 atomic_json(out/'kernel/kernel-metadata.json',{'id':kernel,'title':'[Notebook]ZAIC26_'+out.name.replace('-','_'),'code_file':'notebook.ipynb','language':'python','kernel_type':'notebook','is_private':True,'enable_gpu':True,'enable_internet':True,'dataset_sources':[dataset],'competition_sources':[],'kernel_sources':[manifest['model']['source']]})
 def stage(name,args,timeout=120):
  assert not json.loads(Path('outputs/train-state.json').read_text()).get('user_paused')
  attempted=out/(name+'-attempted.json');assert not attempted.exists();atomic_json(attempted,{'time':timestamp(),'account':alias,'job':out.name})
  p=subprocess.run([cli,*args],env=env,capture_output=True,text=True,timeout=timeout)
  (out/(name+'.local.log')).write_text(p.stdout+p.stderr);atomic_json(out/(name+'-result.json'),{'time':timestamp(),'exit':p.returncode});print(json.dumps({'account':alias,'job':out.name,'stage':name,'exit':p.returncode}),flush=True);return p
 p=stage('dataset-create',['datasets','create','-p',str(out/'upload')]);assert p.returncode==0,'Inspect create receipt;no blind retry'
 for n in range(6):
  p=stage(f'dataset-status-{n+1:02d}',['datasets','status',dataset],55)
  if p.returncode==0 and p.stdout.strip().lower()=='ready':break
  if n<5:time.sleep(5)
 else:raise RuntimeError('Dataset not ready;claim retained,no kernelpush')
 p=stage('kernel-push',['kernels','push','-p',str(out/'kernel'),'--accelerator','NvidiaTeslaT4','--timeout','39600']);assert p.returncode==0 and 'version 1 successfully pushed' in p.stdout.lower(),'Inspect push receipt;never blind retry'
 now=datetime.datetime.now(datetime.timezone.utc);nextstatus=(now+datetime.timedelta(minutes=15)).isoformat()
 with edit_claims() as claims:
  c=next(c for c in claims['claims'] if c['job']==out.name and c['session']=='R');assert c['status']=='claimed';c.update(status='running',pushed_at=timestamp(),next_status_after=nextstatus)
 for name in ['generation.json','tasks.jsonl']:shutil.copy2(out/'payload'/name,out/name)
 receipt={'time':timestamp(),'account':alias,'job':out.name,'kernel':kernel,'dataset':dataset,'private':True,'next_status_after':nextstatus,'bundle_sha256':cpu['bundle_sha256'],'gate':str(gate),'gpu_hours_estimate':11.0};atomic_json(out/'launch-receipt.json',receipt)
 # Remove only uploaded staging with exact hashes and remote recovery receipts.
 payload=out/'payload';files={str(p.relative_to(payload)):digest(p) for p in payload.rglob('*') if p.is_file()};size=sum(p.stat().st_size for p in payload.rglob('*') if p.is_file());tar=out/'upload/bundle.tar.gz';size+=tar.stat().st_size
 recovery={'dataset':dataset,'version':1,'bundle_sha256':cpu['bundle_sha256'],'kernel':kernel+'/1'}
 atomic_json(out/'payload.DELETED.json',{'time':timestamp(),'session':'R','files_sha256':files,'recovery':recovery});atomic_json(Path(str(tar)+'.DELETED.json'),{'time':timestamp(),'session':'R','sha256':digest(tar),'bytes':tar.stat().st_size,'recovery':recovery});shutil.rmtree(payload);tar.unlink()
 with locked('outputs/cleanup/ledger.jsonl'):
  with Path('outputs/cleanup/ledger.jsonl').open('a') as f:f.write(json.dumps({'time':timestamp(),'session':'R','freed_gib':size/2**30,'df_after_gib':shutil.disk_usage('.').free/2**30,'items':[str(payload),str(tar)]})+'\n')
 print(json.dumps({'account':alias,'job':out.name,'status':'running','next_status_after':nextstatus}),flush=True)
