from pathlib import Path
import os, json, hashlib
from kagglesdk.kernels.types.kernels_api_service import ApiListKernelSessionOutputRequest

mapping=json.load(open('kaggle/accounts.local.json'))
claim=next(c for c in json.load(open('outputs/handoff/kaggle-claims.json'))['claims'] if c['job']=='v20-g0-b-03')
folder=Path(mapping['acc9']).expanduser()
os.environ['KAGGLE_CONFIG_DIR']=str(folder)
os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
from kaggle.api.kaggle_api_extended import KaggleApi
api=KaggleApi()
api.authenticate()
owner,slug=claim['kernel_slug'].split('/')
allfiles=[]
token=None
with api.build_kaggle_client() as client:
    for page in range(50):
        req=ApiListKernelSessionOutputRequest()
        req.user_name=owner
        req.kernel_slug=slug
        req.version_label=api._kernel_version_label('1')
        api._set_paging(req,100,token)
        response=client.kernels.kernels_api_client.list_kernel_session_output(req)
        allfiles.extend([{k:v for k,v in f.to_dict().items() if 'url' not in k.lower()} for f in response.files or []])
        token=response.next_page_token
        if not token:break
    else:raise RuntimeError('Unfinished output pagination')
root=Path('work/v208-i08')
selected=[f for f in allfiles if any(x in f.get('fileName','') for x in ('adapter_config.json','adapter_model.safetensors','README.md'))]
(root/'b03-adapter-inventory.json').write_text(json.dumps({'files':selected,'total_files':len(allfiles)},indent=2))
print(json.dumps({'files':selected,'total_files':len(allfiles)}),flush=True)
out=root/'adapter-metadata'
paths,cursor=api.kernels_output(claim['kernel_slug']+'/1',str(out),file_pattern=r'(^|/)(adapter_config[.]json|README[.]md)$',quiet=True,page_size=100)
pins=json.load(open('kaggle/jobs/v20-i08-merge-b-01/plan.local.json'))['adapter_sha256']
checks=[{'path':str(Path(p).relative_to(out)),'sha256':hashlib.sha256(Path(p).read_bytes()).hexdigest(),'matches_expected':hashlib.sha256(Path(p).read_bytes()).hexdigest()==pins.get(Path(p).name)} for p in paths if Path(p).name in pins]
(root/'adapter-metadata-check.json').write_text(json.dumps(checks,indent=2))
print(json.dumps(checks),flush=True)
