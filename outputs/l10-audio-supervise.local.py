from pathlib import Path
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import os, json, subprocess, shutil, signal, hashlib
job='l10-dynamic-audio152-01'
def now(): return datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
def atomic(p,d):
 p=Path(p); t=p.with_suffix(p.suffix+'.tmp-L'); t.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n'); t.replace(p)
assert shutil.disk_usage('.').free/2**30>=120
control=json.loads(Path('outputs/v9-p-best-mac-audio152-01.run.json').read_text())
source=Path('outputs/l10-audio-control-source/lifemate'); source.mkdir(parents=True,exist_ok=True)
for name,digest in control['source_sha256'].items():
 data=subprocess.check_output(['git','show',control['commit']+':src/lifemate/'+name])
 assert hashlib.sha256(data).hexdigest()==digest,name
 target=source/name
 if target.exists(): assert target.read_bytes()==data
 else: target.write_bytes(data)
assert hashlib.sha256(Path('outputs/dev-ab.json').read_bytes()).hexdigest()==control['manifest_sha256']
assert not Path('outputs/'+job+'.jsonl').exists()
lock=Path('outputs/handoff/mac-model.lockdir'); lock.mkdir()
owner={'session':'L','job':job,'started_at':now().isoformat(timespec='seconds'),'deadline':(now()+timedelta(hours=1)).isoformat(timespec='seconds'),'status':'running','source_snapshot':str(source),'control':'v9-p-best-mac-audio152-01'}
atomic(lock/'owner.json',owner)
cmd=['../../.venv-full/bin/python','scripts/l10_dynamic_fewshot.py','infer','--root','data','--manifest','outputs/dev-ab.json','--partition','dev-A','--split','train','--backend','mlx','--controller','native','--model','models/qwen3.5-4b-4bit','--block-repeated-calls','--fewshot-bank','outputs/e5-fewshot-bank-v4-02','--fewshot-token-budget','2048','--min-generation-seconds','3','--timeout','60','--max-steps','10','--max-tokens','256','--context-limit','16384','--output','outputs/'+job+'.jsonl','--asr-model','models/v7-b-asr2-8bit-01','--asr-backend','mlx','--asr-language','Vietnamese']
env=dict(os.environ,PYTHONPATH='outputs/l10-audio-control-source:scripts',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
try:
 with Path('outputs/'+job+'.local.log').open('x') as log:
  p=subprocess.Popen(cmd,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
  owner.update(pid=p.pid,command=cmd,core_sha_parity=True,script_sha256=hashlib.sha256(Path('scripts/l10_dynamic_fewshot.py').read_bytes()).hexdigest())
  atomic(lock/'owner.json',owner); atomic('outputs/handoff/mac-model.json',owner); atomic('outputs/'+job+'.launch.local.json',owner)
  print(json.dumps(owner),flush=True)
  try: rc=p.wait(timeout=3540)
  except subprocess.TimeoutExpired:
   os.killpg(p.pid,signal.SIGINT)
   try: rc=p.wait(timeout=15)
   except subprocess.TimeoutExpired:
    os.killpg(p.pid,signal.SIGTERM)
    try: rc=p.wait(timeout=15)
    except subprocess.TimeoutExpired: os.killpg(p.pid,signal.SIGKILL); rc=p.wait(timeout=5)
  owner.update(status='complete' if rc==0 else 'failed_or_capped',exit_code=rc,finished_at=now().isoformat(timespec='seconds'))
  atomic('outputs/'+job+'.exit.local.json',owner); atomic('outputs/handoff/mac-model.json',owner)
  print('finished',rc,flush=True)
finally:
 if (lock/'owner.json').exists() and json.loads((lock/'owner.json').read_text()).get('job')==job:
  (lock/'owner.json').unlink(); lock.rmdir()
