"""Grant only the required private LifeMate sources to authorized accounts."""
import copy,datetime,json,os,sys
from pathlib import Path
from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from kagglesdk.security.types.iam_service import GetIamPolicyRequest,SetIamPolicyRequest
sys.path.insert(0,'outputs/kaggle/group-sharing-20261105-01')
sys.path.insert(0,'work/v23a')
from checkpoint_source import transfer_for
from share_records import metadata,principals
os.umask(0o077)
root=Path('work/v22/c1178-public');mapping=json.loads(Path('kaggle/accounts.local.json').read_text())
load=lambda p:json.loads(Path(p).read_text())
def token(account):return (Path(mapping[account]).expanduser()/'access_token').read_text().strip()
jobid,target_account_arg=sys.argv[1:];public_manifest=load('outputs/handoff/v22/A8-friday-public.json')
r=next(r for arm in public_manifest['arms'].values() for r in arm['shards'] if r['job']==jobid and r['account']==target_account_arg)
parent=next(c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job']==r['source_job']);checkpoint=parent['kernel_slug']
transport=transfer_for(parent['job'], r['checkpoint'], inference=True)
checkpoint_kind='datasets' if transport else 'kernels'
if transport: checkpoint=transport['dataset_ref']
assert transport or parent['last_remote_status']=='COMPLETE', 'Failed kernel needs a verified checkpoint dataset'
asr=r['asr_source']['kernel'];asr_owner=r['asr_source']['account']
summary=[]
for label,kind,ref,owner_account,target_account in [(jobid+'-checkpoint',checkpoint_kind,checkpoint,parent['account'],target_account_arg),(jobid+'-asr','kernels',asr,asr_owner,target_account_arg)]:
 with KaggleClient(api_token=token(target_account)) as client:
  req=IntrospectTokenRequest();req.token=client.api_token
  target=client.security.oauth_client.introspect_token(req);assert target.active
  try:readable=metadata(client,{'kind':kind,'ref':ref})['isPrivate']
  except Exception as error:
   if getattr(getattr(error,'response',None),'status_code',None) not in (401,403):raise
   readable=False
 with KaggleClient(api_token=token(owner_account)) as client:
  req=IntrospectTokenRequest();req.token=client.api_token
  owner=client.security.oauth_client.introspect_token(req);assert owner.active and owner.username==ref.split('/')[0]
  meta=metadata(client,{'kind':kind,'ref':ref});assert meta['isPrivate']
  request=GetIamPolicyRequest.from_dict({'resourceId':{'type':'KAGGLE_RESOURCE_TYPE_'+kind.upper(),'id':meta['id']}})
  before=client.security.iam_client.get_iam_policy(request).to_dict();changed=False
  bindings=copy.deepcopy(before.get('bindings',[]))
  if not readable and not any(m.get('user',{}).get('id')==target.user_id for b in bindings for m in b.get('members',[])):
   viewer=next((b for b in bindings if b['role']=='CANONICAL_ROLE_VIEWER'),None)
   if viewer is None:viewer={'role':'CANONICAL_ROLE_VIEWER','members':[]};bindings.append(viewer)
   viewer.setdefault('members',[]).append({'user':{'id':target.user_id}})
   client.security.iam_client.set_iam_policy(SetIamPolicyRequest.from_dict({'resourceId':request.to_dict()['resourceId'],'policy':{'bindings':bindings}}));changed=True
  after=client.security.iam_client.get_iam_policy(request).to_dict()
  assert before['owner']==after['owner'] and principals(before)<=principals(after)
  assert metadata(client,{'kind':kind,'ref':ref})['isPrivate']
  assert any(m.get('group',{}).get('id')==5572999 for b in after.get('bindings',[]) if b['role']=='CANONICAL_ROLE_EDITOR' for m in b.get('members',[]))
  (root/f'{label}-{target_account}-sharing.private.json').write_text(json.dumps({'ref':ref,'before':before,'after':after}))
 with KaggleClient(api_token=token(target_account)) as client:assert metadata(client,{'kind':kind,'ref':ref})['isPrivate']
 summary.append({'time':datetime.datetime.now().astimezone().isoformat(),'source':label,'target':target_account,'scoped_viewer_added':changed,'private':True,'group_editor_preserved':True,'metadata_read':True})
(root/('c2-c1178-'+target_account_arg+'-source-access.json')).write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary))
