import ast,copy,datetime,hashlib,json,os,sys
from pathlib import Path
sys.path[:0]=['scripts','outputs/kaggle/group-sharing-20261105-01']
from kaggle_claims import edit_claims
from share_records import metadata,principals
from kagglesdk import KaggleClient
from kagglesdk.security.types.iam_service import GetIamPolicyRequest,SetIamPolicyRequest
account='acc9';jobid='v20-i11-liger-b-01';job=Path('kaggle/jobs')/jobid;root=Path('outputs/kaggle')/jobid/'launch'
load=lambda p:json.loads(Path(p).read_text());now=lambda:datetime.datetime.now().astimezone()
def save(name,obj): (root/name).write_text(json.dumps(obj,indent=2,default=str)+'\n')
assert not (root/'push-result.json').exists() and not (root/'transport-recovery-attempt.json').exists()
pre=load(job/'preflight.json');assert load(job/'cpu-preflight.json')['passed']
assert pre['notebook_sha256']==hashlib.sha256((job/'kernel/notebook.ipynb').read_bytes()).hexdigest()
assert (job/'kernel/notebook.ipynb').stat().st_size<1_000_000 and pre['estimate_hours']==0.75
mapping=load('kaggle/accounts.local.json');folder=Path(mapping[account]).expanduser()
os.environ['KAGGLE_CONFIG_DIR']=str(folder);os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
from kaggle.api.kaggle_api_extended import KaggleApi
api=KaggleApi();api.authenticate()
meta=load(job/'kernel/kernel-metadata.json');owner=meta['id'].split('/')[0];assert meta['id'].endswith('/zaic26-'+jobid)
q=api.quota_view().gpu_quota;remaining=(q.total_time_allowed-q.time_used-q.time_reserved).total_seconds()/3600
assert remaining>=0.75 and q.time_reserved.total_seconds()==0
inventory=[]
for kernel in api.kernels_list(mine=True,page_size=100,sort_by='dateRun'):
 info=json.loads(kernel.to_json());last=info.get('lastRunTime')
 if last and datetime.datetime.fromisoformat(last.replace('Z','+00:00'))<now()-datetime.timedelta(days=2):continue
 status=str(api.kernels_status(kernel.ref).status).split('.')[-1]
 if status not in {'COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED'}:
  with KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as c:
   assert metadata(c,{'kind':'kernels','ref':kernel.ref})['enableGpu'] is False
 inventory.append({'ref':kernel.ref,'status':status})
with KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as c:
 assert metadata(c,{'kind':'datasets','ref':meta['dataset_sources'][0]})['isPrivate']
save('recovery-inventory.json',{'time':now().isoformat(),'remaining_hours':remaining,'reserved_seconds':0,'kernels':inventory})
with edit_claims(handoff='research/lifemate/V20-NOW.md') as doc:
 claim=next(c for c in doc['claims'] if c['job']==jobid);assert claim['status']=='claimed' and claim['account']==account
 assert not any(c['job']!=jobid and c['account']==account and c['status'] in {'claimed','running','unavailable'} for c in doc['claims'])
 claim.update(kernel_slug=meta['id'],quota_at_claim=remaining,expected_end=(now()+datetime.timedelta(seconds=2700)).isoformat(),note='I11 paired backward-only; <1MB source repair; same pinned wheel and B03 recipe; zero optimizer updates')
save('transport-recovery-attempt.json',{'time':now().isoformat(),'source_bytes':pre['notebook_bytes'],'cap_hours':0.75})
try:
 result=api.kernels_push(str(job/'kernel'),timeout='2700',acc='NvidiaTeslaT4').to_dict();save('push-result.json',result)
except Exception as e:
 response=getattr(e,'response',None);save('recovery-error.json',{'type':type(e).__name__,'response':(response.text if response is not None else str(e)).replace(owner,'<account>')})
 raise
actual=result['ref'].removeprefix('/code/');assert actual.split('/')[0]==owner
with edit_claims(handoff='research/lifemate/V20-NOW.md') as doc:
 claim=next(c for c in doc['claims'] if c['job']==jobid)
 claim.update(status='running',kernel_slug=actual,submitted_at=now().isoformat(),notebook_version=result['versionNumber'],expected_end=(now()+datetime.timedelta(seconds=2700)).isoformat(),next_status_after=(now()+datetime.timedelta(minutes=15)).isoformat())
assert not result.get('invalidDatasetSources') and not result.get('invalidKernelSources') and not result.get('error')
node=next(n for n in ast.parse(Path('work/v208-i11/launch.py').read_text()).body if isinstance(n,ast.FunctionDef) and n.name=='share')
exec(compile(ast.Module(body=[node],type_ignores=[]),'share-existing','exec'))
share('kernels',actual)
with KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as c:
 m=metadata(c,{'kind':'kernels','ref':actual})
 assert m['isPrivate'] and m['enableGpu'] and len(m.get('datasetDataSources',[]))==1
 save('attachment.private.json',m)
save('privacy.json',{'verified_private':True,'group_sharing':'Editor verified','input_access_verified':True})
print(json.dumps({'job':jobid,'account':account,'submitted':True,'version':result['versionNumber'],'private_shared':True,'cap_hours':0.75}),flush=True)
