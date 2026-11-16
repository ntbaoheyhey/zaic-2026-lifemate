import json,os,subprocess
from pathlib import Path
account='acc8';folder=Path(json.loads(Path('kaggle/accounts.local.json').read_text())[account]).expanduser()
env={**os.environ,'KAGGLE_CONFIG_DIR':str(folder),'KAGGLE_API_TOKEN':(folder/'access_token').read_text().strip()}
cli=str(Path('~/.kaggle-venv/bin/kaggle').expanduser())
base=Path('outputs/v11-p/source-metadata-acc8-01');base.mkdir()
for name,ref,pattern in [('llm','gianghuongtruong/notebook-zaic26-v8-r-main-merge-fp16-02/1',r'merged-llm-fp16/(run|download-manifest)\.json$'),('asr','thanhthanh0217/notebook-zaic26-v7-b-asr2-epoch-01',r'asr-lora-result/(run|summary)\.json$')]:
 with (base/(name+'.log')).open('x') as log:
  p=subprocess.run([cli,'kernels','output',ref,'-p',str(base/name),'--file-pattern',pattern,'--page-size','200','-q'],env=env,stdout=log,stderr=subprocess.STDOUT,timeout=50)
 print(json.dumps({'source':name,'exit_code':p.returncode,'files':[str(p.relative_to(base)) for p in (base/name).rglob('*.json')]}))
