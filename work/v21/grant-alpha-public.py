"""Grant only the required private LifeMate sources to authorized accounts."""
import copy,datetime,json,os,sys
from pathlib import Path
from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from kagglesdk.security.types.iam_service import GetIamPolicyRequest,SetIamPolicyRequest
sys.path.insert(0,'outputs/kaggle/group-sharing-20261105-01')
from share_records import metadata,principals
os.umask(0o077)
root=Path('work/v21');mapping=json.loads(Path('kaggle/accounts.local.json').read_text())
load=lambda p:json.loads(Path(p).read_text())
def token(account):return (Path(mapping[account]).expanduser()/'access_token').read_text().strip()
claims=load('outputs/handoff/kaggle-claims.json')['claims']
summary=[]
for label,job,target_account in [('r1-a070-public','v21-r1-seg01','acc11'),('r1-a070-public','v21-r1-seg01','acc15'),('c2-a070-public','v21-c2-seg01-r02','acc12'),('c2-a070-public','v21-c2-seg01-r02','acc16')]:
 ref=load('kaggle/jobs/'+job+'/kernel/kernel-metadata.json')['id']
 owner_account=next(c['account'] for c in claims if c['job']==job)
 with KaggleClient(api_token=token(target_account)) as client:
  req=IntrospectTokenRequest();req.token=client.api_token
  target=client.security.oauth_client.introspect_token(req);assert target.active
  try:readable=metadata(client,{'kind':'kernels','ref':ref})['isPrivate']
  except Exception as error:
   if getattr(getattr(error,'response',None),'status_code',None) not in (401,403):raise
   readable=False
 with KaggleClient(api_token=token(owner_account)) as client:
  req=IntrospectTokenRequest();req.token=client.api_token
  owner=client.security.oauth_client.introspect_token(req);assert owner.active and owner.username==ref.split('/')[0]
  meta=metadata(client,{'kind':'kernels','ref':ref});assert meta['isPrivate']
  request=GetIamPolicyRequest.from_dict({'resourceId':{'type':'KAGGLE_RESOURCE_TYPE_KERNELS','id':meta['id']}})
  before=client.security.iam_client.get_iam_policy(request).to_dict();changed=False
  bindings=copy.deepcopy(before.get('bindings',[]))
  if not readable and not any(m.get('user',{}).get('id')==target.user_id for b in bindings for m in b.get('members',[])):
   viewer=next((b for b in bindings if b['role']=='CANONICAL_ROLE_VIEWER'),None)
   if viewer is None:viewer={'role':'CANONICAL_ROLE_VIEWER','members':[]};bindings.append(viewer)
   viewer.setdefault('members',[]).append({'user':{'id':target.user_id}})
   client.security.iam_client.set_iam_policy(SetIamPolicyRequest.from_dict({'resourceId':request.to_dict()['resourceId'],'policy':{'bindings':bindings}}));changed=True
  after=client.security.iam_client.get_iam_policy(request).to_dict()
  assert before['owner']==after['owner'] and principals(before)<=principals(after)
  assert metadata(client,{'kind':'kernels','ref':ref})['isPrivate']
  assert any(m.get('group',{}).get('id')==5572999 for b in after.get('bindings',[]) if b['role']=='CANONICAL_ROLE_EDITOR' for m in b.get('members',[]))
  (root/f'{label}-{target_account}-sharing.private.json').write_text(json.dumps({'ref':ref,'before':before,'after':after}))
 with KaggleClient(api_token=token(target_account)) as client:assert metadata(client,{'kind':'kernels','ref':ref})['isPrivate']
 summary.append({'time':datetime.datetime.now().astimezone().isoformat(),'source':label,'target':target_account,'scoped_viewer_added':changed,'private':True,'group_editor_preserved':True,'metadata_read':True})
(root/'alpha-public-source-access.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary))
