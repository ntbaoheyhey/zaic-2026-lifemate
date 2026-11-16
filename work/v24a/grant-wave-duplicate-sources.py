"""Grant only the required private LifeMate sources to authorized accounts."""
import copy,datetime,json,os,sys
from pathlib import Path
from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from kagglesdk.security.types.iam_service import GetIamPolicyRequest,SetIamPolicyRequest
sys.path.insert(0,'outputs/kaggle/group-sharing-20261105-01')
from share_records import metadata,principals
sys.path[:0]=['scripts']
sys.path.insert(0, 'work/v22')
from friday_public_asr import resolve
os.umask(0o077)
root=Path('work/v24a/wave-sources');root.mkdir(parents=True,exist_ok=True);mapping=json.loads(Path('kaggle/accounts.local.json').read_text())
load=lambda p:json.loads(Path(p).read_text())
def token(account):return (Path(mapping[account]).expanduser()/'access_token').read_text().strip()
manifest=load('outputs/handoff/v22/v251A-W2a-duplicates.json')
arm=sys.argv[1];assert arm in manifest['arms']
record=manifest['arms'][arm];target_account_arg=record['account']
summary=[]
asr=resolve({'asr_for_eval':record['asr_selected_record']})['source']
resources=[('friday-'+arm+'-input-'+str(n),'datasets','acc1',ref) for n,ref in enumerate(record['dataset_sources'])]
resources.append(('friday-'+arm+'-selected-asr','datasets' if 'dataset' in asr else 'kernels',asr['account'],asr.get('dataset') or asr['kernel']))
sys.path.insert(0,'work/v23a')
from checkpoint_source import transfer_for
claims=load('outputs/handoff/kaggle-claims.json')['claims']
plan=load('kaggle/jobs/'+record['job']+'/plan.local.json')
if plan.get('resume'):
 parent=next(c for c in claims if c['job']==plan['resume']['parent_job'])
 transport=transfer_for(parent['job'])
 assert transport or parent['last_remote_status']=='COMPLETE'
 resources.append(('pilot-parent-'+arm,'datasets' if transport else 'kernels',parent['account'],transport['dataset_ref'] if transport else parent['kernel_slug']))
initial=next(c for c in claims if c['job']==plan['init_spec']['job'])
resources.append(('synth-base-init','kernels',initial['account'],initial['kernel_slug']))

for label,kind,owner_account,ref in resources:
 target_account=target_account_arg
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
(root/('friday-'+arm+'-'+target_account_arg+'-source-access.json')).write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary))
