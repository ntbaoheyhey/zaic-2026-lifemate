import json,os,subprocess,sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
account=sys.argv[1];assert account in {f'acc{i}' for i in range(1,9)}
folder=Path(json.loads(Path('kaggle/accounts.local.json').read_text())[account]).expanduser()
env={**os.environ,'KAGGLE_CONFIG_DIR':str(folder),'KAGGLE_API_TOKEN':(folder/'access_token').read_text().strip()}
cli=str(Path('~/.kaggle-venv/bin/kaggle').expanduser())
result={'account':account,'checked_at':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),'sources':{}}
for name,ref in [('llm','gianghuongtruong/notebook-zaic26-v8-r-main-merge-fp16-02/1'),('asr','thanhthanh0217/notebook-zaic26-v7-b-asr2-epoch-01')]:
 proc=subprocess.run([cli,'kernels','files',ref,'--page-size','200','--format','json'],env=env,text=True,capture_output=True,timeout=50)
 entry={'ref':ref,'exit_code':proc.returncode}
 if proc.returncode==0:
  entry['listing']=json.loads(proc.stdout)
 else:entry['error']='Source listing failed; no access assumed'
 result['sources'][name]=entry
out=Path(f'outputs/v11-p/source-access-20261105-01-{account}.json')
with out.open('x') as f:json.dump(result,f,indent=2)
print(json.dumps({'account':account,'sources':{k:{'exit_code':v['exit_code'],'listing_type':type(v.get('listing')).__name__} for k,v in result['sources'].items()}}))
