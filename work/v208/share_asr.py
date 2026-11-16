import copy,json,os,sys,datetime
from pathlib import Path
from kagglesdk import KaggleClient
from kagglesdk.security.types.iam_service import GetIamPolicyRequest,SetIamPolicyRequest
from kaggle.api.kaggle_api_extended import KaggleApi
sys.path.insert(0,'outputs/kaggle/group-sharing-20261105-01')
from share_records import metadata,principals
os.umask(0o077)
root=Path('work/v208');mapping=json.loads(Path('kaggle/accounts.local.json').read_text())
ids=json.loads(Path('work/v206-accounts-11-13/identities.private.json').read_text());byaccount={r['account']:r for r in ids}
ref=json.loads(Path('kaggle/jobs/v20-g0-r-03/kernel/kernel-metadata.json').read_text())['kernel_sources'][0]
owner=next(r['account'] for r in ids if r['username']==ref.split('/')[0])
def token(a):return (Path(mapping[a]).expanduser()/'access_token').read_text().strip()
with KaggleClient(api_token=token(owner)) as c:
 m=metadata(c,{'kind':'kernels','ref':ref});assert m['isPrivate']
 req=GetIamPolicyRequest.from_dict({'resourceId':{'type':'KAGGLE_RESOURCE_TYPE_KERNELS','id':m['id']}})
 before=c.security.iam_client.get_iam_policy(req).to_dict();bindings=copy.deepcopy(before.get('bindings',[]))
 viewer=next((b for b in bindings if b['role']=='CANONICAL_ROLE_VIEWER'),None)
 if viewer is None:viewer={'role':'CANONICAL_ROLE_VIEWER','members':[]};bindings.append(viewer)
 uid=byaccount['acc11']['user_id']
 if not any(x.get('user',{}).get('id')==uid for b in bindings for x in b.get('members',[])):
  viewer['members'].append({'user':{'id':uid}})
  c.security.iam_client.set_iam_policy(SetIamPolicyRequest.from_dict({'resourceId':req.to_dict()['resourceId'],'policy':{'bindings':bindings}}))
 after=c.security.iam_client.get_iam_policy(req).to_dict()
 assert principals(before)<=principals(after) and before['owner']==after['owner']
 assert metadata(c,{'kind':'kernels','ref':ref})['isPrivate']
 assert any(x.get('group',{}).get('id')==5572999 for b in after['bindings'] if b['role']=='CANONICAL_ROLE_EDITOR' for x in b.get('members',[]))
 (root/'asr-sharing.private.json').write_text(json.dumps({'ref':ref,'before':before,'after':after,'private':True},indent=2))
os.environ['KAGGLE_CONFIG_DIR']=str(Path(mapping['acc11']).expanduser());os.environ['KAGGLE_API_TOKEN']=token('acc11')
api=KaggleApi();api.authenticate()
dest=root/'asr-source-read';dest.mkdir(exist_ok=True)
files,cursor=api.kernels_output(ref,path=str(dest),file_pattern=r'.*run\.json$',quiet=True,page_size=100)
assert files
(root/'asr-access.json').write_text(json.dumps({'account':'acc11','private':True,'scoped_viewer':True,'actual_metadata_file_read':True,'files_read':len(files),'time':datetime.datetime.now().astimezone().isoformat()},indent=2))
print('acc11 ASR2 private source read verified')
