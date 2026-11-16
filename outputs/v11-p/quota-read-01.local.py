import json, os, subprocess, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
account=sys.argv[1]
assert account in {f'acc{i}' for i in range(1,9)}
folder=Path(json.loads(Path('kaggle/accounts.local.json').read_text())[account]).expanduser()
config={**os.environ,'KAGGLE_CONFIG_DIR':str(folder),'KAGGLE_API_TOKEN':(folder/'access_token').read_text().strip()}
result={'account':account,'checked_at':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),'source':'kaggle quota --format json'}
proc=subprocess.run([str(Path('~/.kaggle-venv/bin/kaggle').expanduser()),'quota','--format','json'],env=config,text=True,capture_output=True,timeout=50)
result['exit_code']=proc.returncode
if proc.returncode==0:
 result['quota']=json.loads(proc.stdout)
else:
 result['error']='CLI error; inspect redacted local stderr if needed'
out=Path(f'outputs/v11-p/quota-20261105-01-{account}.json')
with out.open('x') as f:json.dump(result,f,indent=2)
print(json.dumps(result))
