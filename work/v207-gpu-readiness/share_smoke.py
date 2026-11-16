import datetime,json,os,sys
from pathlib import Path
from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from kagglesdk.security.types.iam_service import GetIamPolicyRequest,SetIamPolicyRequest
sys.path.insert(0,'outputs/kaggle/group-sharing-20261105-01')
from share_records import principals,metadata
ROOT=Path(sys.argv[2]);GROUP=5572999;EDITOR='CANONICAL_ROLE_EDITOR'
now=lambda:datetime.datetime.now().astimezone().isoformat(timespec='seconds')
def save(path,data):
 temp=path.with_suffix('.tmp');temp.write_text(json.dumps(data,indent=2)+'\n');os.replace(temp,path)
account=json.loads((ROOT/'claim.json').read_text())['account'];folder=Path(json.loads(Path('kaggle/accounts.local.json').read_text())[account]).expanduser()
job=Path('outputs/kaggle')/json.loads((ROOT/'claim.json').read_text())['job'];kernel=json.loads((job/'kernel/kernel-metadata.json').read_text());dataset=json.loads((job/'upload/dataset-metadata.json').read_text())
with KaggleClient(api_token=(folder/'access_token').read_text().strip()) as c:
 req=IntrospectTokenRequest();req.token=c.api_token;ident=c.security.oauth_client.introspect_token(req)
 assert ident.active and ident.username
 for kind,ref in [(sys.argv[1], (dataset['id'] if sys.argv[1]=='datasets' else kernel['id']))]:
  assert ref.split('/')[0].lower()==ident.username.lower();assert job.name in ref
  path=ROOT/('sharing-'+kind+'.json');
  r={'account':account,'kind':kind,'ref':ref};meta=metadata(c,r);assert meta['isPrivate'] is True and meta['id']>0
  r['id']=meta['id'];resource={'type':'KAGGLE_RESOURCE_TYPE_'+kind.upper(),'id':r['id']};request=GetIamPolicyRequest.from_dict({'resourceId':resource});before=(json.loads(path.read_text())['policy_before'] if path.exists() else c.security.iam_client.get_iam_policy(request).to_dict())
  assert before['owner']['user']['avatar']['userName'].lower()==ident.username.lower()
  required=principals(before);current=c.security.iam_client.get_iam_policy(request).to_dict();members=[m for b in current.get('bindings',[]) if b['role']==EDITOR for m in b.get('members',[])]
  receipt={**r,'time':now(),'group_id':GROUP,'private_before':True,'metadata_before':meta,'policy_before':before,'verified':False};save(path,receipt)
  if not any(m.get('group',{}).get('id')==GROUP for m in members):
   members.append({'group':{'id':GROUP}});body={'resourceId':resource,'policy':{'bindings':[{'role':EDITOR,'members':members}]}};receipt.update(action='add_editor',request=body);save(path,receipt);response=c.security.iam_client.set_iam_policy(SetIamPolicyRequest.from_dict(body));receipt['set_response']=response.to_dict();save(path,receipt)
  else:receipt['action']='already_editor'
  after=c.security.iam_client.get_iam_policy(request).to_dict();aftermeta=metadata(c,r)
  assert required<=principals(after) and before['owner']==after['owner']
  target=[m['group'] for b in after['bindings'] if b['role']==EDITOR for m in b.get('members',[]) if m.get('group',{}).get('id')==GROUP];assert target and target[0]['id']==GROUP
  assert aftermeta['isPrivate'] is True and aftermeta['id']==r['id']
  group_folder=Path(json.loads(Path('kaggle/accounts.local.json').read_text())['acc1']).expanduser()
  with KaggleClient(api_token=(group_folder/'access_token').read_text().strip()) as group_client:
   group_policy=group_client.security.iam_client.get_iam_policy(request).to_dict()
   group_entries=[m['group'] for b in group_policy['bindings'] if b['role']==EDITOR for m in b.get('members',[]) if m.get('group',{}).get('id')==GROUP]
   assert group_entries and group_entries[0]['avatar']['name']=='Zalo AI Challenge 2026' and group_entries[0]['avatar']['slug']=='zalo-ai-challenge-2026'
   assert group_policy['owner']==after['owner']
  receipt.update(group_member_verification={'account':'acc1','canonical_name_and_slug':True},policy_after=after,metadata_after=aftermeta,private_after=True,verified=True,verified_at=now());save(path,receipt)
  print(json.dumps({'kind':kind,'group_id':GROUP,'role':'Editor','private':True,'verified':True}),flush=True)
