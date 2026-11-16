import json, os, re, subprocess, sys
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
root=Path.cwd()
alias, action, *args=sys.argv[1:]
config=json.loads((root/'kaggle/accounts.local.json').read_text())
cred=Path(config[alias]).expanduser()
env=os.environ.copy(); env['KAGGLE_API_TOKEN']=(cred/'access_token').read_text().strip(); env['KAGGLE_CONFIG_DIR']=str(cred)
cli=str(Path.home()/'.kaggle-venv/bin/kaggle')
if action=='quota': cmd=['quota','--format','json']
elif action=='datasets': cmd=['datasets','list','--mine','--format','json']
elif action=='inventory': cmd=['kernels','list','--mine','--page-size','100','--sort-by','dateRun','--format','json']
elif action=='status':
 meta=json.loads((Path(args[0])/'kernel/kernel-metadata.json').read_text()); cmd=['kernels','status',meta['id']]
elif action=='dataset-status':
 meta=json.loads((Path(args[0])/'dataset/dataset-metadata.json').read_text()); cmd=['datasets','status',meta['id']]
else: raise ValueError('Unknown action')
p=subprocess.run([cli,*cmd],env=env,text=True,capture_output=True)
raw=p.stdout+p.stderr
safe=re.sub(r'https?://\S+','[private-url]',raw)
safe=re.sub(r'\b[^\s/\"\']+/(notebook-[\w-]+|zaic[\w-]+)',r'[account]/\1',safe)
if action=='datasets' and p.returncode==0:
 raw_json=p.stdout[p.stdout.find('['):]; d=json.loads(raw_json); print('private dataset inventory count',len(d))
elif action=='inventory' and p.returncode==0:
 d=json.loads(p.stdout)
 if isinstance(d,dict): print('inventory_keys',list(d)); items=d.get('kernels',d.get('items',[]))
 else: items=d
 for x in items[:20]: print(json.dumps({k:(str(v).rsplit('/',1)[-1] if k in ['ref','id'] else v) for k,v in x.items() if k in ['ref','id','lastRunTime','status','isPrivate']},ensure_ascii=False))
else: print(safe[:4500])
print(json.dumps({'account':alias,'action':action,'exit':p.returncode,'at':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(timespec='seconds')}))
sys.exit(p.returncode)
