import concurrent.futures,datetime,json,os,sys
from pathlib import Path
from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from kagglesdk.kernels.types.kernels_api_service import ApiGetAcceleratorQuotaStatisticsRequest
root=Path('work/v208-accounts-14-15');os.umask(0o077)
mapping=json.loads(Path('kaggle/accounts.local.json').read_text())
for i in (14,15):mapping.setdefault(f'acc{i}',str(Path.home()/f'.kaggle-acc{i}'))
claims=json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims']
def check(item):
 account,folder=item;folder=Path(folder).expanduser();token=(folder/'access_token').read_text().strip()
 assert token.startswith('KGAT_')
 row={'account':account,'time':datetime.datetime.now().astimezone().isoformat(),'credential_directory_mode':oct(folder.stat().st_mode&0o777),'token_mode':oct((folder/'access_token').stat().st_mode&0o777)}
 try:
  with KaggleClient(api_token=token) as c:
   req=IntrospectTokenRequest();req.token=token;r=c.security.oauth_client.introspect_token(req)
   assert r.active and r.username and r.user_id
   row.update(authenticated=True,username=r.username,user_id=r.user_id)
   stats=c.kernels.kernels_api_client.get_accelerator_quota_statistics(ApiGetAcceleratorQuotaStatisticsRequest());q=stats.gpu_quota
   row.update(allowed_hours=q.total_time_allowed.total_seconds()/3600,used_hours=q.time_used.total_seconds()/3600,reserved_hours=q.time_reserved.total_seconds()/3600,remaining_hours=(q.total_time_allowed-q.time_used-q.time_reserved).total_seconds()/3600,refresh_time=str(stats.quota_refresh_time))
 except Exception as e:row.update(error_type=type(e).__name__,http_status=getattr(getattr(e,'response',None),'status_code',None))
 row['active_local_claims']=[c['job'] for c in claims if c['account']==account and c['status'] in ('claimed','running','unavailable')]
 return row
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:rows=list(ex.map(check,mapping.items()))
(root/'identities.private.json').write_text(json.dumps(rows,indent=2)+'\n')
public=[{k:v for k,v in x.items() if k not in ('username','user_id')} for x in rows]
(root/'quota.json').write_text(json.dumps(public,indent=2)+'\n')
for row in public:print(json.dumps(row),flush=True)
valid=[x for x in rows if x.get('authenticated') and not x.get('error_type')]
assert len(valid)==15 and len(set(x['user_id'] for x in rows))==15,'Account validation incomplete or duplicate'
assert all(x['credential_directory_mode']=='0o700' and x['token_mode']=='0o600' for x in rows if x['account'] in ('acc14','acc15'))
p=Path('kaggle/accounts.local.json');current=json.loads(p.read_text());assert all(mapping[k]==v for k,v in current.items())
tmp=p.with_suffix('.json.tmp');tmp.write_text(json.dumps(mapping,indent=2)+'\n');tmp.chmod(0o600);tmp.replace(p)
print(json.dumps({'registered':['acc14','acc15'],'total_accounts':len(mapping),'unique_verified_identities':15}))
