import ast,datetime,json,os,sys,copy
from pathlib import Path
sys.path[:0]=['scripts','outputs/kaggle/group-sharing-20261105-01']
from kaggle_claims import edit_claims
from share_records import metadata,principals
from kagglesdk import KaggleClient
from kagglesdk.security.types.iam_service import GetIamPolicyRequest,SetIamPolicyRequest
account,jobid=sys.argv[1:];job=Path('kaggle/jobs')/jobid;root=Path('outputs/kaggle')/jobid/'launch';pre=json.loads((job/'preflight.json').read_text())
mapping=json.loads(Path('kaggle/accounts.local.json').read_text());folder=Path(mapping[account]).expanduser();os.environ['KAGGLE_CONFIG_DIR']=str(folder);os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
from kaggle.api.kaggle_api_extended import KaggleApi
api=KaggleApi();api.authenticate();now=lambda:datetime.datetime.now().astimezone()
def save(name,v):(root/name).write_text(json.dumps(v,indent=2,default=str)+'\n')
meta=json.loads((job/'kernel/kernel-metadata.json').read_text());owner=meta['id'].split('/')[0];meta['id']=owner+'/zaic26-'+jobid
claim=next(c for c in json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims'] if c['job']==jobid);assert claim['status']=='claimed' and claim['account']==account
assert api.quota_view().gpu_quota.time_reserved.total_seconds()==0
assert not any(k.ref==meta['id'] for k in api.kernels_list(mine=True,page_size=100))
(job/'kernel/kernel-metadata.json').write_text(json.dumps(meta,indent=2))
try:
 result=api.kernels_push(str(job/'kernel'),timeout=str(pre['hard_wall_seconds']),acc='NvidiaTeslaT4').to_dict();save('push-result.json',result)
except Exception as e:
 response=getattr(e,'response',None);error={'type':type(e).__name__,'response':response.text if response is not None else str(e)};save('repair-error.json',error);print(json.dumps(error));raise SystemExit(1)
actual=result['ref'].removeprefix('/code/');assert actual.split('/')[0]==owner;meta['id']=actual;(job/'kernel/kernel-metadata.json').write_text(json.dumps(meta,indent=2))
with edit_claims(handoff='research/lifemate/V20-NOW.md') as doc:
 c=next(c for c in doc['claims'] if c['job']==jobid);c.update(status='running',kernel_slug=actual,submitted_at=now().isoformat(),notebook_version=result['versionNumber'],expected_end=(now()+datetime.timedelta(seconds=pre['hard_wall_seconds'])).isoformat(),next_status_after=(now()+datetime.timedelta(minutes=15)).isoformat())
tree=ast.parse(Path('work/v208/launch.py').read_text());node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='share');exec(compile(ast.Module(body=[node],type_ignores=[]),'share-existing','exec'))
share('kernels',actual);save('privacy.json',{'verified_private':True,'group_sharing':'Editor verified'})
print(json.dumps({'job':jobid,'account':account,'submitted':True,'version':result['versionNumber'],'private_shared':True}))
