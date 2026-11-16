import datetime,hashlib,json,os,sys
from pathlib import Path
sys.path.insert(0,'outputs/kaggle/group-sharing-20261105-01')
from share_records import metadata
from kagglesdk import KaggleClient
mapping=json.loads(Path('kaggle/accounts.local.json').read_text())
folder=Path(mapping['acc14']).expanduser();token=(folder/'access_token').read_text().strip()
os.environ['KAGGLE_CONFIG_DIR']=str(folder);os.environ['KAGGLE_API_TOKEN']=token
from kaggle.api.kaggle_api_extended import KaggleApi
api=KaggleApi();api.authenticate()
ref=json.loads(Path('work/v208-i08/dataset-transfer/dataset-attempt.private.json').read_text())['ref']
report={'time':datetime.datetime.now().astimezone().isoformat(),'account':'acc14','resource':'hash-pinned B03 private adapter dataset'}
try:
 with KaggleClient(api_token=token) as c:
  m=metadata(c,{'kind':'datasets','ref':ref});assert m['isPrivate']
 dest=Path('work/v208-prefill/source-read');dest.mkdir(exist_ok=True)
 api.dataset_download_file(ref,'adapter_config.json',path=str(dest),quiet=True,unzip=True)
 expected=json.loads(Path('kaggle/jobs/v20-i08-merge-b-02/plan.local.json').read_text())['adapter_sha256']['adapter_config.json']
 assert hashlib.sha256((dest/'adapter_config.json').read_bytes()).hexdigest()==expected
 report.update(private=True,actual_small_file_read=True,hash_match=True)
except Exception as e:
 report.update(error_type=type(e).__name__,http_status=getattr(getattr(e,'response',None),'status_code',None))
Path('work/v208-prefill/source-access.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
