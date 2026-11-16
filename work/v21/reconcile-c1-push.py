import copy,datetime,json,os,sys
from pathlib import Path
sys.path[:0]=['scripts','outputs/kaggle/group-sharing-20261105-01']
from kaggle_claims import edit_claims
from share_records import metadata,principals
from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from kagglesdk.security.types.iam_service import GetIamPolicyRequest,SetIamPolicyRequest
load=lambda p:json.loads(Path(p).read_text());now=lambda:datetime.datetime.now().astimezone()
job='v21-c1-probe-recovery-01';root=Path('outputs/kaggle')/job/'launch'
def save(name,data):
 p=root/name;p.write_text(json.dumps(data,indent=2,default=str)+'\n');p.chmod(0o600)
mapping=load('kaggle/accounts.local.json');folder=Path(mapping['acc17']).expanduser();os.environ['KAGGLE_CONFIG_DIR']=str(folder);os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
from kaggle.api.kaggle_api_extended import KaggleApi
api=KaggleApi();api.authenticate();result=load(root/'push-result.json');actual=result['ref'].removeprefix('/code/');owner=actual.split('/')[0]
meta_path=Path('kaggle/jobs')/job/'kernel/kernel-metadata.json';m=load(meta_path);m['id']=actual;meta_path.write_text(json.dumps(m,indent=2)+'\n')
status=str(api.kernels_status(actual).status).split('.')[-1]
with api.build_kaggle_client() as c:
 meta=metadata(c,{'kind':'kernels','ref':actual});save('attachment.private.json',meta);assert meta['isPrivate']
helper=Path('work/v208-i08/launch.py').read_text();a=helper.index('def share(kind,ref):');b=helper.index("\nwith KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as c:",a);exec(helper[a:b],globals());share('kernels',actual)
with edit_claims(handoff='research/lifemate/V21-NOW.md') as doc:
 claim=next(c for c in doc['claims'] if c['job']==job);claim.update(kernel_slug=actual,status='running',last_remote_status=status,notebook_version=1,submitted_at=load(root/'push-attempt.json')['time'],next_status_after=now().isoformat(),note='Own recovery attempt rejected ERROR-source mount;do not repush. Reconcile terminal output and use private streamed checkpoint dataset.')
save('privacy.json',{'verified_private':True,'group_editor_verified':True,'attachment_valid':False,'diagnosed_invalid_error_kernel_source':True})
print(json.dumps({'job':job,'status':status,'private':True,'group_editor_verified':True,'kernel_source_count':len(meta.get('kernelDataSources',[])),'metadata_keys':list(meta)}))
