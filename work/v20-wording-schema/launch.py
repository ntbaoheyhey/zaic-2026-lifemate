import datetime,hashlib,json,os,sys
from pathlib import Path
sys.path.insert(0,'scripts')
from kaggle_claims import edit_claims
account='acc7';jobid='v20-g2-wording-intent-02';job=Path('kaggle/jobs')/jobid;out=Path('outputs/kaggle')/jobid;receipt=out/'launch';receipt.mkdir(parents=True,exist_ok=False)
load=lambda p:json.loads(Path(p).read_text());now=lambda:datetime.datetime.now().astimezone()
def save(name,data):(receipt/name).write_text(json.dumps(data,indent=2,default=str)+'\n')
pre=load(job/'preflight.json');meta=load(job/'kernel/kernel-metadata.json')
assert pre['estimate_hours']==0.44 and pre['hard_wall_seconds']==1584 and pre['slots']==50
assert not pre['evaluation_labels_uploaded'] and not pre['final_states_uploaded'] and not pre['reference_hashes_uploaded']
assert pre['notebook_sha256']==hashlib.sha256((job/'kernel/notebook.ipynb').read_bytes()).hexdigest() and meta['is_private'] is True
assert 'G2-wording-intent-01' in Path('outputs/handoff/v20/BOARD.md').read_text()
assert 'Ran 1632 tests' in Path('.worktrees/train/work/v20-wording-schema-full-tests.log').read_text()
assert 'OK (skipped=32)' in Path('.worktrees/train/work/v20-wording-schema-full-tests.log').read_text()
assert 'All checks passed!' in Path('.worktrees/train/work/v20-wording-schema-ruff.log').read_text()
assert load('outputs/handoff/v20/g2-wording-intent-02/cpu-preflight.json')['status']=='PASS'
assert pre['aggregate_reserved']<=4
assert pre['retry_number']==1 and pre['pilot_aggregate_reserved']<=0.75
assert pre['request_sha256']==hashlib.sha256(Path('outputs/handoff/v20/g2-wording-intent-01/requests.json').read_bytes()).hexdigest()
for name,pin in pre['files_sha256'].items():
 if name.startswith('scripts/'):assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==pin
folder=Path(load('kaggle/accounts.local.json')[account]).expanduser();os.environ['KAGGLE_CONFIG_DIR']=str(folder);os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
from kaggle.api.kaggle_api_extended import KaggleApi
from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
api=KaggleApi();api.authenticate()
with KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as client:
 r=IntrospectTokenRequest();r.token=client.api_token;identity=client.security.oauth_client.introspect_token(r);assert identity.active;owner=identity.username
meta['id']=meta['id'].replace('<KAGGLE_OWNER>',owner);(job/'kernel/kernel-metadata.json').write_text(json.dumps(meta,indent=2)+'\n')
q=api.quota_view().gpu_quota;remaining=(q.total_time_allowed-q.time_used-q.time_reserved).total_seconds()/3600;assert remaining>=0.44+3
inventory=[]
for kernel in api.kernels_list(mine=True,page_size=100,sort_by='dateRun'):
 info=json.loads(kernel.to_json());last=info.get('lastRunTime')
 if last and datetime.datetime.fromisoformat(last.replace('Z','+00:00'))<now()-datetime.timedelta(days=2):continue
 status=str(api.kernels_status(kernel.ref).status).split('.')[-1];inventory.append({'ref':kernel.ref,'status':status});assert status in {'COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED'}
save('inventory.json',{'at':now().isoformat(),'remaining':remaining,'kernels':inventory})
claim={'account':account,'session':'V20','job':jobid,'kernel_slug':meta['id'],'status':'claimed','claimed_at':now().isoformat(),'expected_end':(now()+datetime.timedelta(seconds=1584)).isoformat(),'gpu_hours_estimate':0.44,'quota_at_claim':remaining,'retry_of':'v20-g2-wording-intent-01','retry_number':1,'note':'Section9.5 single schema repair;50same requests;0.44h;pilot aggregate0.746363<=0.75;batch1reserved2.860944<=4;same exact-lock/manual18/20 gate'}
with edit_claims(handoff='research/lifemate/V20-NOW.md') as doc:
 assert sum(c['status'] in {'running','claimed'} for c in doc['claims'])<4
 assert not any(c['account']==account and c['status'] in {'running','claimed','unavailable'} for c in doc['claims'])
 assert not any(c['job']==jobid for c in doc['claims']);doc['claims'].append(claim)
save('claim.json',claim);save('push-attempt.json',{'at':now().isoformat()})
r=api.kernels_push(str(job/'kernel'),acc='NvidiaTeslaT4').to_dict();save('push-result.json',r);assert r['versionNumber']==1
actual=r['ref'].removeprefix('/code/');assert actual==meta['id']
with edit_claims(handoff='research/lifemate/V20-NOW.md') as doc:
 c=next(c for c in doc['claims'] if c['job']==jobid);c.update(status='running',submitted_at=now().isoformat(),notebook_version=1,next_status_after=(now()+datetime.timedelta(minutes=15)).isoformat())
api.kernels_pull(actual,path=str(receipt/'remote'),metadata=True)
remote=load(receipt/'remote/kernel-metadata.json');assert remote['is_private'] is True
save('privacy.json',{'verified_private':True,'group_sharing':'not changed; user-controlled'})
print(json.dumps({'job':jobid,'account':account,'submitted':True,'private':True}))
