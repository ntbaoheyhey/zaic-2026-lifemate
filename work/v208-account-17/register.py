import datetime,getpass,json,os,re,stat
from pathlib import Path
from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
root=Path('work/v208-account-17');root.chmod(0o700)
mapping_path=Path('kaggle/accounts.local.json');mapping=json.loads(mapping_path.read_text())
token=getpass.getpass('New Kaggle token (hidden): ').strip()
assert re.fullmatch(r'KGAT_[0-9a-f]{32}',token),'Invalid token format'
def identity(value):
 with KaggleClient(api_token=value) as client:
  req=IntrospectTokenRequest();req.token=value
  r=client.security.oauth_client.introspect_token(req)
  assert r.active,'Inactive account credential'
  return r.username,getattr(r,'user_id',None)
new_username,new_id=identity(token)
existing=None
for account,config in mapping.items():
 folder=Path(config).expanduser();prior=(folder/'access_token').read_text().strip()
 if prior==token:
  existing=account;break
 username,_=identity(prior)
 if username==new_username:
  existing=account;break
account=existing or 'acc'+str(max(int(k[3:]) for k in mapping)+1)
assert existing or account=='acc17','Unexpected concurrent account registration'
if existing is None:
 folder=Path('~/.kaggle-acc17').expanduser()
 folder.mkdir(mode=0o700,exist_ok=False)
 fd=os.open(folder/'access_token',os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 with os.fdopen(fd,'w') as stream:stream.write(token+'\n')
 mapping[account]=str(folder)
 tmp=mapping_path.with_suffix('.json.tmp')
 fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 with os.fdopen(fd,'w') as stream:stream.write(json.dumps(mapping,indent=2)+'\n')
 os.replace(tmp,mapping_path)
else:folder=Path(mapping[account]).expanduser()
os.environ['KAGGLE_CONFIG_DIR']=str(folder);os.environ['KAGGLE_API_TOKEN']=token
from kaggle.api.kaggle_api_extended import KaggleApi
api=KaggleApi();api.authenticate();q=api.quota_view().gpu_quota
report={'account':account,'time':datetime.datetime.now().astimezone().isoformat(),'authenticated':True,'existing_account':existing is not None,'total_accounts':len(mapping),'distinct_from_existing_identities':existing is None,'remaining_hours':(q.total_time_allowed-q.time_used-q.time_reserved).total_seconds()/3600,'reserved_hours':q.time_reserved.total_seconds()/3600,'credential_directory_mode':oct(stat.S_IMODE(folder.stat().st_mode)),'token_mode':oct(stat.S_IMODE((folder/'access_token').stat().st_mode)),'gpu_runtime_verified':False}
for name,value in [('registration.json',report),('identity.private.json',{'account':account,'username':new_username,'user_id':new_id})]:
 p=root/name;p.write_text(json.dumps(value,indent=2)+'\n');p.chmod(0o600)
print(json.dumps(report),flush=True)
