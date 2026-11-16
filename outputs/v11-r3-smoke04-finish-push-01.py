import datetime,json,os,shutil,subprocess
from pathlib import Path
from kaggle_claims import edit_claims
from lifemate.run_io import atomic_json,timestamp
from r11_rationalize import digest
job='v11-r3-expand-smoke-04';out=Path('outputs/kaggle')/job;account='acc8'
assert not (out/'kernel-push-attempted.json').exists()
metadata=json.loads((out/'kernel/kernel-metadata.json').read_text());assert metadata['is_private'] is True
folder=Path(json.loads(Path('kaggle/accounts.local.json').read_text())[account]).expanduser();env={**os.environ,'KAGGLE_CONFIG_DIR':str(folder),'KAGGLE_API_TOKEN':(folder/'access_token').read_text().strip()};cli=str(Path('~/.kaggle-venv/bin/kaggle').expanduser())
assert json.loads((out/'dataset-create-result.json').read_text())['exit']==0
assert not json.loads(Path('outputs/train-state.json').read_text()).get('user_paused')
p=subprocess.run([cli,'datasets','status',metadata['dataset_sources'][0]],env=env,capture_output=True,text=True,timeout=60)
(out/'dataset-status-retry01.local.log').write_text(p.stdout+p.stderr);atomic_json(out/'dataset-status-retry01-result.json',{'time':timestamp(),'exit':p.returncode})
assert p.returncode==0 and p.stdout.strip().lower()=='ready',p.stdout+p.stderr
with edit_claims() as d:
 c=next(c for c in d['claims'] if c['job']==job and c['session']=='R');assert c['status']=='claimed'
assert not json.loads(Path('outputs/train-state.json').read_text()).get('user_paused')
atomic_json(out/'kernel-push-attempted.json',{'time':timestamp(),'job':job})
p=subprocess.run([cli,'kernels','push','-p',str(out/'kernel'),'--accelerator','NvidiaTeslaT4','--timeout','1500'],env=env,capture_output=True,text=True,timeout=120)
(out/'kernel-push.local.log').write_text(p.stdout+p.stderr);atomic_json(out/'kernel-push-result.json',{'time':timestamp(),'exit':p.returncode})
assert p.returncode==0 and 'version 1 successfully pushed' in p.stdout.lower(),p.stdout+p.stderr
with edit_claims() as d:
 c=next(c for c in d['claims'] if c['job']==job and c['session']=='R');c.update(status='running',pushed_at=timestamp(),next_status_after=(datetime.datetime.now(datetime.timezone.utc)+datetime.timedelta(minutes=15)).isoformat())
for name in ('generation.json','tasks.jsonl'):shutil.copy2(out/'payload'/name,out/name)
atomic_json(out/'launch-receipt.json',{'time':timestamp(),'account':account,'kernel':metadata['id'],'dataset':metadata['dataset_sources'][0],'private':True,'next_status_after':c['next_status_after'],'bundle_sha256':digest(out/'generation.json')})
print(json.dumps({'job':job,'status':'running','next_status_after':c['next_status_after']}))
