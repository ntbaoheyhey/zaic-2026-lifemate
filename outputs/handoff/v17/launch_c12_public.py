import datetime,json,os,sys,subprocess,hashlib
from pathlib import Path
sys.path[:0]=['scripts','src']
from kaggle_claims import edit_claims
from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
stage,account,jobid=sys.argv[1:]
job=Path('outputs/kaggle')/jobid
assert jobid in ['v17-c12-appliance-ambiguity-public-p0-01','v17-c12-appliance-ambiguity-public-p1-01']
assert account in ('acc1','acc2','acc3','acc4','acc6','acc8')
preflight=json.loads((job/'preflight.json').read_text())
assert len(preflight['four_layout_preflight'])==4
assert preflight['labels_uploaded'] is False and preflight['gold_transcripts_uploaded'] is False
assert hashlib.sha256((job/'upload/bundle.tar.gz').read_bytes()).hexdigest()==preflight['archive_sha256']
from kaggle_public_shards import require_passed_gate
base=Path('outputs/kaggle/v17-c12-appliance-ambiguity-a152-01/results')
gate=json.loads((base/'a152-gate.json').read_text())
gate_run=json.loads((base/'predictions.run.json').read_text())
probe=not gate['passed']
require_passed_gate(gate_run,gate,allow_v17_probe=probe)
assert preflight['gate_required_at_launch'] is True
assert gate['package_sha256']==preflight['package_sha256']
assert gate['entrypoint_sha256']==preflight['entrypoint_sha256']
claims=json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims']
lineage={c['account'] for c in claims if c['job'].startswith('v17-c12-appliance-ambiguity-')}
assert len(lineage|{account})<=3
root=Path('outputs/handoff/v17')/(jobid+'-launch');root.mkdir(exist_ok=True)
now=lambda:datetime.datetime.now().astimezone()
def record(name,obj):
 with (root/name).open('x') as f:json.dump(obj,f,indent=2,default=str)
def serial(obj):return obj.to_dict() if hasattr(obj,'to_dict') else json.loads(obj.to_json())
folder=Path(json.loads(Path('kaggle/accounts.local.json').read_text())[account]).expanduser()
os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip();os.environ['KAGGLE_CONFIG_DIR']=str(folder)
from kaggle.api.kaggle_api_extended import KaggleApi
api=KaggleApi();api.authenticate()
assert hashlib.sha256((job/'kernel/notebook.ipynb').read_bytes()).hexdigest()==json.loads((job/'preflight.json').read_text())['notebook_sha256']
q=api.quota_view().gpu_quota;remaining=(q.total_time_allowed-q.time_used-q.time_reserved).total_seconds()/3600
assert remaining>=6.0
if stage=='create':
 with KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as client:
  req=IntrospectTokenRequest();req.token=client.api_token;identity=client.security.oauth_client.introspect_token(req);assert identity.active;owner=identity.username
 meta=json.loads((job/'kernel/kernel-metadata.json').read_text());assert meta['is_private'] is True
 meta['id']=meta['id'].replace('<KAGGLE_OWNER>',owner);meta['dataset_sources']=[x.replace('<KAGGLE_OWNER>',owner) for x in meta['dataset_sources']]
 (job/'kernel/kernel-metadata.json').write_text(json.dumps(meta,indent=2))
 (job/'upload/dataset-metadata.json').write_text(json.dumps({'id':meta['dataset_sources'][0],'title':'ZAIC26 '+jobid,'licenses':[{'name':'CC0-1.0'}]},indent=2))
 inventory=[]
 for index,kernel in enumerate(api.kernels_list(mine=True,page_size=100,sort_by='dateRun')):
  last_run=datetime.datetime.fromisoformat(json.loads(kernel.to_json())['lastRunTime'].replace('Z','+00:00'))
  if index>=5 and last_run < now()-datetime.timedelta(days=2):continue
  status=str(api.kernels_status(kernel.ref).status).split('.')[-1];inventory.append({'ref':kernel.ref,'status':status})
  assert status in ('COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED')
 record('inventory.json',{'checked_at':now().isoformat(),'remaining_hours':remaining,'kernels':inventory})
 claim={'account':account,'session':'V17','job':jobid,'kernel_slug':meta['id'],'status':'claimed','claimed_at':now().isoformat(),'expected_end':(now()+datetime.timedelta(hours=3)).isoformat(),'gpu_hours_estimate':3,'quota_at_claim':remaining,'note':'v17 '+jobid+'; explicit FP16; input-only private bundle; one-factor ablation or frozen package check.'}
 with edit_claims(handoff='research/lifemate/V17-NOW.md') as doc:
  assert not any(c['account']==account and c['status'] in ('running','claimed','unavailable') for c in doc['claims'])
  assert not any(c['job']==jobid for c in doc['claims']);doc['claims'].append(claim)
 record('claim.json',claim);record('dataset-attempt.json',{'time':now().isoformat()})
 result=api.dataset_create_new(str(job/'upload'),public=False,quiet=True,convert_to_csv=False);record('dataset-result.json',serial(result))
 subprocess.run([sys.executable,'outputs/handoff/v15/share_exact.py','datasets',str(root)],check=True)
 print(json.dumps({'stage':'private-dataset-created-shared','account':account,'job':jobid}),flush=True)
elif stage=='push':
 meta=json.loads((job/'kernel/kernel-metadata.json').read_text())
 shared=json.loads((root/'sharing-datasets.json').read_text());assert shared['verified'] and shared['private_after'] and shared['ref']==meta['dataset_sources'][0]
 status=json.loads(api.dataset_status(meta['dataset_sources'][0],format='json'));record('dataset-status.json',status);assert status['status']=='ready'
 with edit_claims(handoff='research/lifemate/V17-NOW.md') as doc:
  c=next(c for c in doc['claims'] if c['job']==jobid);assert c['status']=='claimed' and c['account']==account
  assert sum(c['account']==account and c['status'] in ('running','claimed') for c in doc['claims'])==1
 record('push-attempt.json',{'time':now().isoformat(),'remaining_hours':remaining})
 result=serial(api.kernels_push(str(job/'kernel'),acc='NvidiaTeslaT4'));record('push-result.json',result);assert result.get('versionNumber')==1
 actual=result['ref'].removeprefix('/code/');assert actual.split('/')[0]==meta['id'].split('/')[0] and jobid in actual
 requested=meta['id'];meta['id']=actual
 (job/'kernel/kernel-metadata.json').write_text(json.dumps(meta,indent=2)+'\n')
 record('canonical-ref.json',{'requested':requested,'actual':actual,'kernel_id':result['kernelId']})
 stamp=now();next_at=(stamp+datetime.timedelta(minutes=20)).isoformat()
 with edit_claims(handoff='research/lifemate/V17-NOW.md') as doc:
  c=next(c for c in doc['claims'] if c['job']==jobid);c.update(status='running',submitted_at=stamp.isoformat(),next_status_after=next_at,notebook_version=1,kernel_slug=actual,requested_kernel_slug=requested)
 record('running.json',{'account':account,'slug':meta['id'],'time':stamp.isoformat(),'next_status_after':next_at})

 subprocess.run([sys.executable,'outputs/handoff/v15/share_exact.py','kernels',str(root)],check=True)
 print(json.dumps({'stage':'submitted-shared','account':account,'job':jobid,'next_status_after':next_at}),flush=True)
else:raise ValueError(stage)
