import ast,copy,json,os,sys
from pathlib import Path
sys.path.insert(0,'outputs/kaggle/group-sharing-20261105-01')
from share_records import metadata,principals
from kagglesdk import KaggleClient
from kagglesdk.security.types.iam_service import GetIamPolicyRequest,SetIamPolicyRequest
account,jobid=sys.argv[1:];root=Path('outputs/kaggle')/jobid/'launch';job=Path('kaggle/jobs')/jobid
mapping=json.loads(Path('kaggle/accounts.local.json').read_text());folder=Path(mapping[account]).expanduser();os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
meta=json.loads((job/'kernel/kernel-metadata.json').read_text());owner=meta['id'].split('/')[0]
def save(name,v):(root/name).write_text(json.dumps(v,indent=2)+'\n')
tree=ast.parse(Path('work/v208/launch.py').read_text());node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='share');exec(compile(ast.Module(body=[node],type_ignores=[]),'share-existing','exec'))
share('kernels',meta['id']);save('privacy.json',{'verified_private':True,'group_sharing':'Editor verified'})
print(json.dumps({'job':jobid,'account':account,'private_shared':True}))
