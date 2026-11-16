import base64,copy,datetime,hashlib,json,os,sys
from pathlib import Path
from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from kagglesdk.security.types.iam_service import GetIamPolicyRequest,SetIamPolicyRequest
sys.path.insert(0,'outputs/kaggle/group-sharing-20261105-01')
from share_records import metadata,principals
os.umask(0o077)
account=sys.argv[1]
assert account in ('acc17','acc10')
root=Path('work/v2010-i17');mapping=json.loads(Path('kaggle/accounts.local.json').read_text())
def token(a):return (Path(mapping[a]).expanduser()/'access_token').read_text().strip()
plan=json.loads(Path('kaggle/jobs/v20-i17-p-01/plan.local.json').read_text())
spec=json.loads(base64.b64decode(plan['files']['bundle/config.json']))['warm_start_spec']
claims=json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims']
owner_account=next(c['account'] for c in claims if c['job']==spec['job'])
ref=json.loads(Path('kaggle/jobs',spec['job'],'kernel/kernel-metadata.json').read_text())['id']
changed=False
with KaggleClient(api_token=token(account)) as client:
 request=IntrospectTokenRequest();request.token=client.api_token
 target=client.security.oauth_client.introspect_token(request);assert target.active
 uid=target.user_id
 try:
  assert metadata(client,{'kind':'kernels','ref':ref})['isPrivate'];readable=True
 except Exception as error:
  status=getattr(getattr(error,'response',None),'status_code',None)
  if status not in (401,403):raise
  readable=False
with KaggleClient(api_token=token(owner_account)) as client:
 request=IntrospectTokenRequest();request.token=client.api_token
 owner=client.security.oauth_client.introspect_token(request)
 assert owner.active and owner.username==ref.split('/')[0]
 source=metadata(client,{'kind':'kernels','ref':ref});assert source['isPrivate']
 request=GetIamPolicyRequest.from_dict({'resourceId':{'type':'KAGGLE_RESOURCE_TYPE_KERNELS','id':source['id']}})
 before=client.security.iam_client.get_iam_policy(request).to_dict()
 bindings=copy.deepcopy(before.get('bindings',[]))
 if not readable and not any(m.get('user',{}).get('id')==uid for b in bindings for m in b.get('members',[])):
  viewer=next((b for b in bindings if b['role']=='CANONICAL_ROLE_VIEWER'),None)
  if viewer is None:viewer={'role':'CANONICAL_ROLE_VIEWER','members':[]};bindings.append(viewer)
  viewer.setdefault('members',[]).append({'user':{'id':uid}})
  client.security.iam_client.set_iam_policy(SetIamPolicyRequest.from_dict({'resourceId':request.to_dict()['resourceId'],'policy':{'bindings':bindings}}));changed=True
 after=client.security.iam_client.get_iam_policy(request).to_dict()
 assert before['owner']==after['owner'] and principals(before)<=principals(after)
 assert metadata(client,{'kind':'kernels','ref':ref})['isPrivate']
 assert any(m.get('group',{}).get('id')==5572999 for b in after.get('bindings',[]) if b['role']=='CANONICAL_ROLE_EDITOR' for m in b.get('members',[]))
 (root/(account+'-source-sharing.private.json')).write_text(json.dumps({'before':before,'after':after,'ref':ref}))
os.environ['KAGGLE_CONFIG_DIR']=str(Path(mapping[account]).expanduser());os.environ['KAGGLE_API_TOKEN']=token(account)
from kaggle.api.kaggle_api_extended import KaggleApi
api=KaggleApi();api.authenticate()
destination=root/(account+'-source-read');destination.mkdir(exist_ok=True)
pattern='^'+__import__('re').escape(spec['adapter_directory']+'/adapter_config.json')+'$'
files,cursor=api.kernels_output(ref+'/1',str(destination),file_pattern=pattern,quiet=True,force=False,page_size=100)
assert not cursor and files
assert any(hashlib.sha256(Path(p).read_bytes()).hexdigest()==spec['adapter_sha256']['adapter_config.json'] for p in files)
q=api.quota_view().gpu_quota
report={'time':datetime.datetime.now().astimezone().isoformat(),'account':account,'scoped_viewer_added':changed,'private':True,'group_editor_preserved':True,'exact_adapter_config_read':True,'quota_remaining_hours':(q.total_time_allowed-q.time_used-q.time_reserved).total_seconds()/3600,'quota_reserved_hours':q.time_reserved.total_seconds()/3600}
(root/(account+'-access.json')).write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
