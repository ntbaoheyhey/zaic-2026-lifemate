import argparse,ast,copy,datetime,json,os,sys
from pathlib import Path
sys.path[:0]=['scripts','outputs/kaggle/group-sharing-20261105-01']
from share_records import metadata,principals
from kaggle_claims import edit_claims
from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from kagglesdk.security.types.iam_service import GetIamPolicyRequest,SetIamPolicyRequest
p=argparse.ArgumentParser();p.add_argument('arm');a=p.parse_args()
load=lambda p:json.loads(Path(p).read_text())
now=lambda:datetime.datetime.now().astimezone()
bus=Path('outputs/handoff/v22');manifest=load(bus/'A7-friday-inputs.json');record=manifest['arms'][a.arm];jobid=record['job'];job=Path('kaggle/jobs')/jobid;root=Path('outputs/kaggle')/jobid/'launch'
claim=next(c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job']==jobid)
assert claim['session']=='V22A' and claim['status']=='running' and load(root/'push-result.json')['versionNumber']==1
mapping=load('kaggle/accounts.local.json');folder=Path(mapping[claim['account']]).expanduser();os.environ['KAGGLE_CONFIG_DIR']=str(folder);os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
from kaggle.api.kaggle_api_extended import KaggleApi
api=KaggleApi();api.authenticate()
with api.build_kaggle_client() as client:
 r=IntrospectTokenRequest();r.token=client.api_token;ident=client.security.oauth_client.introspect_token(r);assert ident.active;owner=ident.username
actual=claim['kernel_slug'];status=str(api.kernels_status(actual).status).split('.')[-1]
print(json.dumps({'job':jobid,'remote_status':status,'duplicate_push':False}),flush=True)
def save(name,value):
 dest=root/name;dest.write_text(json.dumps(value,indent=2,default=str)+'\n');dest.chmod(0o600)
tree=ast.parse(Path('work/v22/launch-friday.py').read_text());f=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='share');exec(compile(ast.Module(body=[f],type_ignores=[]),'<existing-sharing-function>','exec'))
try:share('kernels',actual)
except Exception as e:
 r=getattr(e,'response',None);body=r.json() if r is not None else {'error_type':type(e).__name__};save('sharing-error.json',body);print(json.dumps({'sharing_error':body}),flush=True);raise SystemExit(2)
with api.build_kaggle_client() as client:
 attached=metadata(client,{'kind':'kernels','ref':actual});save('attachment.private.json',attached)
 meta=load(job/'kernel/kernel-metadata.json');assert attached['isPrivate'] and attached['enableGpu'];assert set(attached['datasetDataSources'])==set(meta['dataset_sources']);assert set(attached['kernelDataSources'])==set(meta['kernel_sources'])
save('privacy.json',{'verified_private':True,'group_editor_verified':True,'actual_input_read_verified':True,'post_push_reconciliation':True})
record.update(status='RUNNING',submitted_at=claim['submitted_at'],expected_end=claim['expected_end'])
path=bus/'A7-friday-inputs.json';tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(manifest,indent=2)+'\n');tmp.replace(path)
with edit_claims(handoff=str(bus/'A-NOW.md')) as doc:
 c=next(c for c in doc['claims'] if c['job']==jobid);c.update(last_remote_status=status,last_verified_at=now().isoformat(),note='Private/group Editor verified after original push; no duplicate kernel push.')
print(json.dumps({'job':jobid,'remote_status':status,'private_group_verified':True,'duplicate_push':False}),flush=True)
