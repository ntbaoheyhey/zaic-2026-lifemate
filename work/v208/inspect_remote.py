import json,os
from pathlib import Path
from kagglesdk import KaggleClient
import sys
sys.path.insert(0,'outputs/kaggle/group-sharing-20261105-01')
from share_records import metadata
mapping=json.loads(Path('kaggle/accounts.local.json').read_text())
for account in ['acc12','acc10','acc11']:
 folder=Path(mapping[account]).expanduser();os.environ['KAGGLE_CONFIG_DIR']=str(folder);os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
 from kaggle.api.kaggle_api_extended import KaggleApi
 api=KaggleApi();api.authenticate();rows=[]
 for k in api.kernels_list(mine=True,page_size=100,sort_by='dateRun'):
  info=json.loads(k.to_json());slug=k.ref.split('/')[-1]
  if any(x in slug for x in ['f1-b','f2-b','g1-b']):
   try:status=str(api.kernels_status(k.ref).status).split('.')[-1]
   except Exception as e:status={'error':type(e).__name__,'response':getattr(e,'response',None).text[:1000] if getattr(e,'response',None) is not None else ''}
   rows.append({'slug':slug,'status':status,'id':info.get('id'),'title':info.get('title'),'lastRunTime':info.get('lastRunTime')})
 print(account,json.dumps(rows),flush=True)
 if account=='acc11':
  ref=json.loads(Path('outputs/kaggle/v20-g1-b-01/launch/dataset-create.json').read_text())['ref']
  try:
   with KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as c:m=metadata(c,{'kind':'datasets','ref':ref});print('dataset',{'id':m['id'],'private':m['isPrivate']},flush=True)
   print('datasetstatus',api.dataset_status(ref,format='json'),flush=True)
  except Exception as e:print('dataseterror',getattr(e,'response',None).text[:1500] if getattr(e,'response',None) is not None else str(e),flush=True)
