import json,os
from pathlib import Path
from datetime import datetime,timezone
account='acc1';ref='nguynlthanhhuy/aic26-14-kaggle-gpu-visual-query-encoder'
folder=Path(json.loads(Path('kaggle/accounts.local.json').read_text())[account]).expanduser()
os.environ.update(KAGGLE_CONFIG_DIR=str(folder),KAGGLE_API_TOKEN=(folder/'access_token').read_text().strip())
from kaggle.api.kaggle_api_extended import KaggleApi,ApiGetKernelRequest
api=KaggleApi();api.authenticate();request=ApiGetKernelRequest();request.user_name,request.kernel_slug=ref.split('/')
with api.build_kaggle_client() as client:
 response=client.kernels.kernels_api_client.get_kernel(request)
m=response.metadata
record={'time':datetime.now(timezone.utc).isoformat(),'account':account,'ref':ref,'metadata':{'ref':m.ref,'current_version_number':m.current_version_number,'last_run_time':str(m.last_run_time),'enable_gpu':m.enable_gpu,'is_private':m.is_private},'model_loaded':False,'remote_mutation':False}
if m.current_version_number:
 versioned=ref+'/'+str(m.current_version_number)
 try:
  status=api.kernels_status(versioned);record['version_status']={'ref':versioned,'status':str(status.status),'failure_message':status.failure_message}
 except Exception as exc:record['version_status']={'ref':versioned,'error':str(exc)}
else:record['version_status']={'error':'No numbered version; no idle assumption.'}
p=Path('outputs/v11-p/p5-version-status-diagnostic-01.json');assert not p.exists();p.write_text(json.dumps(record,indent=2)+'\n');print(json.dumps(record))
