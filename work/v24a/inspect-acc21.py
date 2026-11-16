import json, os, sys
from pathlib import Path
from datetime import datetime
sys.path[:0]=['.worktrees/train/scripts','.worktrees/train/src','outputs/kaggle/group-sharing-20261105-01']
from kaggle_claims import edit_claims, live_admission
from lifemate.run_io import atomic_json
from share_records import metadata
from kaggle.api.kaggle_api_extended import KaggleApi
from kagglesdk import KaggleClient
account='acc21';bus=Path('outputs/handoff/v22')
folder=Path(json.loads(Path('kaggle/accounts.local.json').read_text())[account]).expanduser()
os.environ['KAGGLE_CONFIG_DIR']=str(folder)
os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
api=KaggleApi();api.authenticate()
with edit_claims(handoff=str(bus/'A-NOW.md')) as doc:
 observation=live_admission(api,metadata,doc,'V24A',account,3.2,next_deadline='2026-11-14T23:45:00+07:00')
 observation['account']=account
 atomic_json(bus/'v25A-acc21-D-loan-inventory.json',observation)
resources={'parent':json.loads((bus/'A2D.json').read_text())['top_llm']['dataset_slug'],'asr':json.loads((bus/'B2A.json').read_text())['asr_final']['dataset_slug']}
access={}
with KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as client:
 for label,ref in resources.items():
  try:
   obj=metadata(client,{'kind':'datasets','ref':ref})
   access[label]={'private':obj['isPrivate'],'metadata_read':True,'ref':ref}
  except Exception as error:
   access[label]={'metadata_read':False,'error_type':type(error).__name__,'status_code':getattr(getattr(error,'response',None),'status_code',None),'ref':ref}
result={'time':datetime.now().astimezone().isoformat(),'account':account,'inventory_idle':observation['inventory_idle'],'gpu_hours_remaining':observation['gpu_hours_remaining'],'resources':access,'no_gpu_job_started':True}
atomic_json(bus/'v25A-acc21-D-loan-access.json',result)
print(json.dumps(result),flush=True)
