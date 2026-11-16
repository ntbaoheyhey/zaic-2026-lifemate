import json,os,sys
from pathlib import Path
account,jobid=sys.argv[1:];root=Path('outputs/kaggle')/jobid/'launch';job=Path('kaggle/jobs')/jobid
folder=Path(json.loads(Path('kaggle/accounts.local.json').read_text())[account]).expanduser();os.environ['KAGGLE_CONFIG_DIR']=str(folder);os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
from kaggle.api.kaggle_api_extended import KaggleApi
api=KaggleApi();api.authenticate()
# Inspect existing inventory first: no duplicate successful save/run is allowed.
meta=json.loads((job/'kernel/kernel-metadata.json').read_text());slug=meta['id'].split('/')[-1]
assert not any(k.ref.split('/')[-1].removeprefix('notebook-')==slug.removeprefix('notebook-') for k in api.kernels_list(mine=True,page_size=100))
assert api.quota_view().gpu_quota.time_reserved.total_seconds()==0
try:
 result=api.kernels_push(str(job/'kernel'),timeout=str(json.loads((job/'preflight.json').read_text())['hard_wall_seconds']),acc='NvidiaTeslaT4').to_dict()
 (root/'diagnostic-push-result.json').write_text(json.dumps(result,indent=2));print('Unexpected success: saved receipt; do not repeat')
except Exception as e:
 response=getattr(e,'response',None)
 error={'type':type(e).__name__,'http_status':response.status_code if response is not None else None,'response':response.text[:3000] if response is not None else str(e)}
 (root/'push-error.json').write_text(json.dumps(error,indent=2));print(json.dumps(error))
