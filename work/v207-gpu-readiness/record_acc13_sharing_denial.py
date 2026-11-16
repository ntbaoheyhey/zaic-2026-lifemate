import datetime,json,sys
from pathlib import Path
from kagglesdk import KaggleClient
from kagglesdk.security.types.iam_service import GetIamPolicyRequest
sys.path.insert(0,'outputs/kaggle/group-sharing-20261105-01')
from share_records import metadata,principals
root=Path('outputs/handoff/v20/v20-acc13-gpu-smoke-01-launch')
p=root/'sharing-kernels.json'
r=json.loads(p.read_text())
folder=Path(json.loads(Path('kaggle/accounts.local.json').read_text())['acc13']).expanduser()
with KaggleClient(api_token=(folder/'access_token').read_text().strip()) as c:
 m=metadata(c,{'kind':'kernels','ref':r['ref']})
 after=c.security.iam_client.get_iam_policy(GetIamPolicyRequest.from_dict({'resourceId':{'type':'KAGGLE_RESOURCE_TYPE_KERNELS','id':r['id']}})).to_dict()
 assert m['isPrivate'] is True and after['owner']==r['policy_before']['owner'] and principals(r['policy_before'])<=principals(after)
 group_present=any(x.get('group',{}).get('id')==5572999 for b in after['bindings'] if b['role']=='CANONICAL_ROLE_EDITOR' for x in b.get('members',[]))
 r.update(private_after=True,metadata_after=m,policy_after=after,verified=False,group_editor_present=group_present,group_sharing_error='SetIamPolicy HTTP403; no further write attempted',checked_at=datetime.datetime.now().astimezone().isoformat())
p.write_text(json.dumps(r,indent=2)+'\n')
print(json.dumps({'account':'acc13','private':True,'owner_preserved':True,'group_editor_present':group_present,'group_sharing_error':'SetIamPolicy HTTP403'}))
