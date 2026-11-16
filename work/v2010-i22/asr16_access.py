import copy,datetime,hashlib,json,os,sys
from pathlib import Path
from kagglesdk import KaggleClient
from kagglesdk.security.types.iam_service import GetIamPolicyRequest,SetIamPolicyRequest
sys.path.insert(0,'outputs/kaggle/group-sharing-20261105-01')
from share_records import metadata,principals
os.umask(0o077)
root=Path('work/v2010-i22')
mapping=json.loads(Path('kaggle/accounts.local.json').read_text())
identities=json.loads(Path('work/v208-accounts-14-15/identities.private.json').read_text())
byaccount={r['account']:r for r in identities}
ref=json.loads(Path('kaggle/jobs/v20-g1-b-02/kernel/kernel-metadata.json').read_text())['kernel_sources'][0]
owner_account=next(r['account'] for r in identities if r['username']==ref.split('/')[0])
def token(account):return (Path(mapping[account]).expanduser()/'access_token').read_text().strip()
account='acc16'
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
with KaggleClient(api_token=token(account)) as target_client:
 request=IntrospectTokenRequest();request.token=target_client.api_token
 identity=target_client.security.oauth_client.introspect_token(request)
 assert identity.active and identity.user_id>0
 byaccount[account]={'user_id':identity.user_id,'username':identity.username}

def main():
 readable=False
 with KaggleClient(api_token=token(account)) as client:
  try:
   source=metadata(client,{'kind':'kernels','ref':ref})
   assert source['isPrivate']
   readable=True
  except Exception as error:
   status=getattr(getattr(error,'response',None),'status_code',None)
   if status not in (401,403):raise
 shared=False
 with KaggleClient(api_token=token(owner_account)) as client:
  source=metadata(client,{'kind':'kernels','ref':ref});assert source['isPrivate']
  request=GetIamPolicyRequest.from_dict({'resourceId':{'type':'KAGGLE_RESOURCE_TYPE_KERNELS','id':source['id']}})
  before=client.security.iam_client.get_iam_policy(request).to_dict()
  if not readable:
   bindings=copy.deepcopy(before.get('bindings',[]))
   viewer=next((b for b in bindings if b['role']=='CANONICAL_ROLE_VIEWER'),None)
   if viewer is None:
    viewer={'role':'CANONICAL_ROLE_VIEWER','members':[]};bindings.append(viewer)
   uid=byaccount[account]['user_id']
   if not any(m.get('user',{}).get('id')==uid for b in bindings for m in b.get('members',[])):
    viewer['members'].append({'user':{'id':uid}})
    client.security.iam_client.set_iam_policy(SetIamPolicyRequest.from_dict({'resourceId':request.to_dict()['resourceId'],'policy':{'bindings':bindings}}))
    shared=True
  after=client.security.iam_client.get_iam_policy(request).to_dict()
  assert principals(before)<=principals(after) and before['owner']==after['owner']
  assert metadata(client,{'kind':'kernels','ref':ref})['isPrivate']
  assert any(m.get('group',{}).get('id')==5572999 for b in after.get('bindings',[]) if b['role']=='CANONICAL_ROLE_EDITOR' for m in b.get('members',[]))
  (root/'asr16-sharing.private.json').write_text(json.dumps({'before':before,'after':after,'ref':ref}))
 os.environ['KAGGLE_CONFIG_DIR']=str(Path(mapping[account]).expanduser())
 os.environ['KAGGLE_API_TOKEN']=token(account)
 from kaggle.api.kaggle_api_extended import KaggleApi
 api=KaggleApi();api.authenticate()
 destination=root/'asr16-config-read';destination.mkdir(exist_ok=True)
 files,cursor=api.kernels_output(ref,path=str(destination),file_pattern=r'(^|.*/)config[.]json$',quiet=True,page_size=100)
 assert not cursor and files
 pins=json.loads(Path('models/v7-b-asr2-fp16-01/run.json').read_text())['files_sha256']
 expected=pins['config.json']
 hashes=[hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in files]
 local_config=json.loads(Path('models/v7-b-asr2-fp16-01/config.json').read_text())
 assert any({k:v for k,v in json.loads(Path(p).read_text()).items() if k!='use_cache'}=={k:v for k,v in local_config.items() if k!='use_cache'} for p in files)
 os.environ['KAGGLE_CONFIG_DIR']=str(Path(mapping[owner_account]).expanduser())
 os.environ['KAGGLE_API_TOKEN']=token(owner_account)
 owner_api=KaggleApi();owner_api.authenticate()
 owner_dest=root/'asr16-owner-config-read';owner_dest.mkdir(exist_ok=True)
 owner_files,owner_cursor=owner_api.kernels_output(ref,path=str(owner_dest),file_pattern=r'(^|.*/)config[.]json$',quiet=True,page_size=100)
 assert not owner_cursor
 owner_hashes={str(Path(p).relative_to(owner_dest)):hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in owner_files}
 target_hashes={str(Path(p).relative_to(destination)):hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in files}
 assert target_hashes==owner_hashes
 summary={'time':datetime.datetime.now().astimezone().isoformat(),'account':account,'private':True,'group_editor_preserved':True,'new_scoped_viewer_grant':shared,'config_read_matches_owner_hash':True,'local_config_diff_fields':['use_cache'],'pinned_local_config_embedded_in_g1':True,'downloaded_bytes':sum(Path(p).stat().st_size for p in files),'source_mount_verified':False,'gpu_hours':0}
 (root/'asr16-access.json').write_text(json.dumps(summary,indent=2))
 print(json.dumps(summary),flush=True)
try:main()
except Exception as error:
 import traceback
 print(json.dumps({'line':traceback.extract_tb(error.__traceback__)[-1].lineno,'failed':True,'type':type(error).__name__,'http_status':getattr(getattr(error,'response',None),'status_code',None)}),flush=True)
 raise SystemExit(1)
