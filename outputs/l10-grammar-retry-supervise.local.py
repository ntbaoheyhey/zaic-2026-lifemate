from pathlib import Path
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
import os,json,signal,subprocess,shutil
job='l10-grammar-generate-02'
def now(): return datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
def atomic(p,d):
 p=Path(p);t=p.with_suffix(p.suffix+'.tmp-L');t.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n');t.replace(p)
assert shutil.disk_usage('.').free/2**30>=120
assert not Path('outputs/'+job+'.json').exists()
lock=Path('outputs/handoff/mac-model.lockdir');lock.mkdir()
owner=dict(session='L',job=job,started_at=now().isoformat(),deadline=(now()+timedelta(minutes=5)).isoformat(),status='running')
atomic(lock/'owner.json',owner)
try:
 env=dict(os.environ,PYTHONPATH='src:scripts:outputs/l10-grammar-deps',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
 cmd=['../../.venv-full/bin/python','scripts/l10_grammar_generate.py','--job',job,'--output','outputs/'+job+'.json']
 with Path('outputs/'+job+'.local.log').open('x') as log:
  p=subprocess.Popen(cmd,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
  owner.update(pid=p.pid,command=cmd);atomic('outputs/handoff/mac-model.json',owner);atomic('outputs/'+job+'.launch.local.json',owner);print(job,p.pid,flush=True)
  try:rc=p.wait(timeout=275)
  except subprocess.TimeoutExpired:
   os.killpg(p.pid,signal.SIGINT)
   try:rc=p.wait(timeout=10)
   except subprocess.TimeoutExpired:
    os.killpg(p.pid,signal.SIGTERM)
    try:rc=p.wait(timeout=5)
    except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);rc=p.wait(timeout=5)
  owner.update(status='complete' if rc==0 else 'failed',exit_code=rc,finished_at=now().isoformat());atomic('outputs/'+job+'.exit.local.json',owner);atomic('outputs/handoff/mac-model.json',owner)
finally:
 if json.loads((lock/'owner.json').read_text()).get('job')==job:(lock/'owner.json').unlink();lock.rmdir()
