import copy,datetime,json,sys
from pathlib import Path
from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from kagglesdk.security.types.iam_service import GetIamPolicyRequest,SetIamPolicyRequest
sys.path.insert(0,'outputs/kaggle/group-sharing-20261105-01')
from share_records import metadata,principals
mapping=json.loads(Path('kaggle/accounts.local.json').read_text())
def token(account):return (Path(mapping[account]).expanduser()/'access_token').read_text().strip()
ref=json.loads(Path('kaggle/jobs/v20-i13-lr-b-01/kernel/kernel-metadata.json').read_text())['id']
with KaggleClient(api_token=token('acc11')) as client:
 request=IntrospectTokenRequest();request.token=client.api_token
 target=client.security.oauth_client.introspect_token(request);assert target.active
 uid=target.user_id
with KaggleClient(api_token=token('acc16')) as client:
 request=IntrospectTokenRequest();request.token=client.api_token
 owner=client.security.oauth_client.introspect_token(request)
 assert owner.active and owner.username==ref.split('/')[0]
 source=metadata(client,{'kind':'kernels','ref':ref});assert source['isPrivate']
 request=GetIamPolicyRequest.from_dict({'resourceId':{'type':'KAGGLE_RESOURCE_TYPE_KERNELS','id':source['id']}})
 before=client.security.iam_client.get_iam_policy(request).to_dict()
 bindings=copy.deepcopy(before.get('bindings',[]));changed=False
 if not any(m.get('user',{}).get('id')==uid for b in bindings for m in b.get('members',[])):
  viewer=next((b for b in bindings if b['role']=='CANONICAL_ROLE_VIEWER'),None)
  if viewer is None:viewer={'role':'CANONICAL_ROLE_VIEWER','members':[]};bindings.append(viewer)
  viewer.setdefault('members',[]).append({'user':{'id':uid}})
  client.security.iam_client.set_iam_policy(SetIamPolicyRequest.from_dict({'resourceId':request.to_dict()['resourceId'],'policy':{'bindings':bindings}}));changed=True
 after=client.security.iam_client.get_iam_policy(request).to_dict()
 assert before['owner']==after['owner'] and principals(before)<=principals(after)
 assert metadata(client,{'kind':'kernels','ref':ref})['isPrivate']
 assert any(m.get('group',{}).get('id')==5572999 for b in after.get('bindings',[]) if b['role']=='CANONICAL_ROLE_EDITOR' for m in b.get('members',[]))
 path=Path('work/v2010-i15/source-sharing.private.json')
 path.write_text(json.dumps({'before':before,'after':after,'ref':ref}));path.chmod(0o600)
with KaggleClient(api_token=token('acc11')) as client:assert metadata(client,{'kind':'kernels','ref':ref})['isPrivate']
print(json.dumps({'time':datetime.datetime.now().astimezone().isoformat(),'account':'acc11','scoped_viewer_added':changed,'private':True,'group_editor_preserved':True,'metadata_read':True}))
