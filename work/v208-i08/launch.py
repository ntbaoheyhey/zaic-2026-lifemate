"""Launch an exact private v20.8 preparation after live account checks."""
import copy,datetime,hashlib,json,os,sys,time
from pathlib import Path
sys.path.insert(0,'scripts');sys.path.insert(0,'outputs/kaggle/group-sharing-20261105-01')
from kaggle_claims import edit_claims
from share_records import metadata,principals
from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from kagglesdk.security.types.iam_service import GetIamPolicyRequest,SetIamPolicyRequest
account,jobid=sys.argv[1:];assert (account,jobid)==('acc9','v20-i08-merge-b-01')
job=Path('kaggle/jobs')/jobid;out=Path('outputs/kaggle')/jobid;root=out/'launch';root.mkdir(parents=True,exist_ok=True)
load=lambda p:json.loads(Path(p).read_text());now=lambda:datetime.datetime.now().astimezone()
def save(name,obj):(root/name).write_text(json.dumps(obj,indent=2,default=str)+'\n')
pre=load(job/'preflight.json');assert pre['authorization']=='USER PRE-APPROVED v20.6'
assert pre['notebook_sha256']==hashlib.sha256((job/'kernel/notebook.ipynb').read_bytes()).hexdigest()
assert load(job/'cpu-preflight.json')['passed']
assert not (root/'push-attempt.json').exists()
assert not any(c['job']==jobid for c in load('outputs/handoff/kaggle-claims.json')['claims'])
mapping=load('kaggle/accounts.local.json');folder=Path(mapping[account]).expanduser();os.environ['KAGGLE_CONFIG_DIR']=str(folder);os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
from kaggle.api.kaggle_api_extended import KaggleApi
api=KaggleApi();api.authenticate()
def share(kind,ref):
 with KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as c:
  m=metadata(c,{'kind':kind,'ref':ref});assert m['isPrivate']
  req=GetIamPolicyRequest.from_dict({'resourceId':{'type':'KAGGLE_RESOURCE_TYPE_'+kind.upper(),'id':m['id']}})
  before=c.security.iam_client.get_iam_policy(req).to_dict();assert before['owner']['user']['avatar']['userName']==owner
  bindings=copy.deepcopy(before.get('bindings',[]));editor=next((b for b in bindings if b['role']=='CANONICAL_ROLE_EDITOR'),None)
  if editor is None:editor={'role':'CANONICAL_ROLE_EDITOR','members':[]};bindings.append(editor)
  if not any(x.get('group',{}).get('id')==5572999 for x in editor.get('members',[])):
   editor.setdefault('members',[]).append({'group':{'id':5572999}})
   c.security.iam_client.set_iam_policy(SetIamPolicyRequest.from_dict({'resourceId':req.to_dict()['resourceId'],'policy':{'bindings':bindings}}))
  after=c.security.iam_client.get_iam_policy(req).to_dict();aftermeta=metadata(c,{'kind':kind,'ref':ref})
  assert principals(before)<=principals(after) and before['owner']==after['owner'] and aftermeta['isPrivate']
  assert any(x.get('group',{}).get('id')==5572999 for b in after['bindings'] if b['role']=='CANONICAL_ROLE_EDITOR' for x in b.get('members',[]))
  with KaggleClient(api_token=(Path(mapping['acc1']).expanduser()/'access_token').read_text().strip()) as gc:
   gp=gc.security.iam_client.get_iam_policy(req).to_dict()
   assert any(x.get('group',{}).get('avatar',{}).get('name')=='Zalo AI Challenge 2026' for b in gp['bindings'] for x in b.get('members',[]) if x.get('group',{}).get('id')==5572999)
  save('sharing-'+kind+'.json',{'ref':ref,'private':True,'verified':True,'before':before,'after':after})
with KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as c:
 req=IntrospectTokenRequest();req.token=c.api_token;identity=c.security.oauth_client.introspect_token(req);assert identity.active;owner=identity.username
sources=[];kernels=[load('kaggle/jobs/v20-g0-b-03/kernel/kernel-metadata.json')['id']]
with KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as c:
 for ref in kernels:assert metadata(c,{'kind':'kernels','ref':ref})['isPrivate']
config_files,cursor=api.kernels_output(kernels[0]+'/1',str(root/'source-read'),file_pattern=r'^fit/adapter/adapter_config[.]json$',quiet=True,force=False,page_size=100)
config_files=[p for p in config_files if Path(p).name=='adapter_config.json']
assert not cursor and len(config_files)==1
expected=load(job/'plan.local.json')['adapter_sha256']['adapter_config.json']
assert hashlib.sha256(Path(config_files[0]).read_bytes()).hexdigest()==expected
save('source-access.json',{'private':True,'actual_adapter_config_read':True,'hash_matches_B03':True})
if pre['arm']=='G1-B':
 kernels=load('kaggle/jobs/v20-g0-r-03/kernel/kernel-metadata.json')['kernel_sources']
 assert load('work/v208/asr-access.json')['actual_metadata_file_read']
 with KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as c:
  for ref in kernels:assert metadata(c,{'kind':'kernels','ref':ref})['isPrivate']
 dataset=owner+'/'+jobid+'-input';sources=[dataset]
 (job/'input/dataset-metadata.json').write_text(json.dumps({'id':dataset,'title':'ZAIC '+jobid+' private inputs','licenses':[{'name':'other'}]}))
 if not (root/'dataset-create.json').exists():
  save('dataset-attempt.json',{'time':now().isoformat()})
  result=api.dataset_create_new(str(job/'input'),public=False,quiet=True,convert_to_csv=False).to_dict();save('dataset-create.json',result)
 for _ in range(60):
  if json.loads(api.dataset_status(dataset,format='json'))['status']=='ready':break
  time.sleep(5)
 else:raise RuntimeError('Dataset not ready; preserve existing creation')
 share('datasets',dataset)
q=api.quota_view().gpu_quota;remaining=(q.total_time_allowed-q.time_used-q.time_reserved).total_seconds()/3600
assert remaining>=pre['estimate_hours'] and q.time_reserved.total_seconds()==0
inventory=[]
for kernel in api.kernels_list(mine=True,page_size=100,sort_by='dateRun'):
 info=json.loads(kernel.to_json());last=info.get('lastRunTime')
 if last and datetime.datetime.fromisoformat(last.replace('Z','+00:00'))<now()-datetime.timedelta(days=2):continue
 status=str(api.kernels_status(kernel.ref).status).split('.')[-1];row={'ref':kernel.ref,'status':status}
 if status not in {'COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED'}:
  with KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as c:
   meta=metadata(c,{'kind':'kernels','ref':kernel.ref});assert meta['enableGpu'] is False
  row['preserved_cpu_only']=True
 inventory.append(row)
save('inventory.json',{'time':now().isoformat(),'remaining_hours':remaining,'quota':q.to_dict(),'kernels':inventory})
meta={'id':owner+'/notebook-zaic26-'+jobid,'title':'ZAIC26 '+jobid,'code_file':'notebook.ipynb','language':'python','kernel_type':'notebook','is_private':True,'enable_gpu':True,'enable_internet':True,'dataset_sources':sources,'competition_sources':[],'kernel_sources':kernels}
(job/'kernel/kernel-metadata.json').write_text(json.dumps(meta,indent=2)+'\n')
claim={'account':account,'session':'V20','job':jobid,'kernel_slug':meta['id'],'status':'claimed','claimed_at':now().isoformat(),'expected_end':(now()+datetime.timedelta(seconds=pre['hard_wall_seconds'])).isoformat(),'gpu_hours_estimate':pre['estimate_hours'],'quota_at_claim':remaining,'authorization':'USER PRE-APPROVED v20.6','attempt':1,'note':pre['arm']+'; one GPU/process; train-only B03 paired20 inference; no training; no eval labels/final states'}
with edit_claims(handoff='research/lifemate/V20-NOW.md') as doc:
 assert not any(c['account']==account and c['status'] in {'running','claimed','unavailable'} for c in doc['claims'])
 assert not any(c['job']==jobid for c in doc['claims']);doc['claims'].append(claim)
save('claim.json',claim);save('push-attempt.json',{'time':now().isoformat()})
result=api.kernels_push(str(job/'kernel'),timeout=str(pre['hard_wall_seconds']),acc='NvidiaTeslaT4').to_dict();save('push-result.json',result)
assert result['versionNumber']==1
actual=result['ref'].removeprefix('/code/');assert actual.split('/')[0]==owner
meta['id']=actual;(job/'kernel/kernel-metadata.json').write_text(json.dumps(meta,indent=2)+'\n')
with edit_claims(handoff='research/lifemate/V20-NOW.md') as doc:
 c=next(c for c in doc['claims'] if c['job']==jobid);c.update(status='running',submitted_at=now().isoformat(),kernel_slug=actual,notebook_version=1,next_status_after=(now()+datetime.timedelta(minutes=15)).isoformat())
share('kernels',actual)
save('privacy.json',{'verified_private':True,'group_sharing':'Editor verified','input_access_verified':True})
print(json.dumps({'job':jobid,'account':account,'submitted':True,'private_shared':True,'cap_hours':pre['estimate_hours']}),flush=True)
