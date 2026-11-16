import copy,datetime,json,os,sys
from pathlib import Path
from kagglesdk import KaggleClient
from kagglesdk.security.types.iam_service import GetIamPolicyRequest,SetIamPolicyRequest
sys.path.insert(0,'outputs/kaggle/group-sharing-20261105-01')
from share_records import metadata,principals
account='acc4';jobid='v20-g0-r-01';root=Path('outputs/kaggle')/jobid/'launch'
load=lambda p:json.loads(Path(p).read_text())
folder=Path(load('kaggle/accounts.local.json')[account]).expanduser();os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
actual=load(root/'push-result.json')['ref'].removeprefix('/code/');owner=actual.split('/')[0]
def save(name,v):(root/name).write_text(json.dumps(v,indent=2,default=str)+'\n')
with KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as c:
 r={'kind':'kernels','ref':actual};m=metadata(c,r);assert m['isPrivate'] is True
 resource={'type':'KAGGLE_RESOURCE_TYPE_KERNELS','id':m['id']};request=GetIamPolicyRequest.from_dict({'resourceId':resource});before=c.security.iam_client.get_iam_policy(request).to_dict();assert before['owner']['user']['avatar']['userName']==owner
 receipt={'account':account,'ref':actual,'metadata_before':m,'policy_before':before,'verified':False};save('sharing-kernels.json',receipt)
 bindings=copy.deepcopy(before.get('bindings',[]));editor='CANONICAL_ROLE_EDITOR';target=next((b for b in bindings if b['role']==editor),None)
 if target is None:target={'role':editor,'members':[]};bindings.append(target)
 if not any(x.get('group',{}).get('id')==5572999 for x in target.setdefault('members',[])):
  target.setdefault('members',[]).append({'group':{'id':5572999}});body={'resourceId':resource,'policy':{'bindings':bindings}}
  receipt['request']=body;save('sharing-kernels.json',receipt);c.security.iam_client.set_iam_policy(SetIamPolicyRequest.from_dict(body))
 after=c.security.iam_client.get_iam_policy(request).to_dict();aftermeta=metadata(c,r)
 assert before['owner']==after['owner'] and principals(before)<=principals(after) and aftermeta['isPrivate'] is True and aftermeta['id']==m['id']
 assert any(x.get('group',{}).get('id')==5572999 for b in after['bindings'] if b['role']==editor for x in b.get('members',[]))
 receipt.update(policy_after=after,metadata_after=aftermeta,verified=True,private_after=True);save('sharing-kernels.json',receipt)
print(json.dumps({'job':jobid,'account':account,'submitted':True,'private_shared':True}),flush=True)
