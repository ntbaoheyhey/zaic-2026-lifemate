import json,os,subprocess,time
from pathlib import Path
from datetime import datetime,timedelta
from autopilot_state import atomic_write,now
base=Path('outputs/v11-p');record=base/'p5-monitor-01.json';lock=base/'p5-monitor.lockdir';lock.mkdir();assert not record.exists()
jobs=[Path('outputs/kaggle')/f'v11-p-mmr-public-p{i}-01' for i in range(2)]
meta={'time':now(),'pid':os.getpid(),'status':'running','model_loaded':False,'jobs':[p.name for p in jobs]};atomic_write(record,meta)
env={**os.environ,'PYTHONPATH':'scripts:src'}
terminal={'COMPLETE','ERROR','CANCELLED','CANCELED','CANCEL_ACKNOWLEDGED'}
def call(command):
 r=subprocess.run(command,env=env,capture_output=True,text=True)
 print(json.dumps({'time':now(),'exit':r.returncode,'output':r.stdout[-1800:],'error':r.stderr[-1500:]}),flush=True)
 assert r.returncode==0
try:
 while True:
  state=json.loads(Path('outputs/autopilot-state.json').read_text())
  if state['user_paused']:meta.update(status='paused-no-remote-cancel');break
  done=[]
  for job in jobs:
   run=json.loads((job/'run.json').read_text())
   if run['status'] not in terminal:
    if datetime.fromisoformat(now())>datetime.fromisoformat(run['submitted_at'])+timedelta(seconds=run['gpu_budget_seconds']+1200):raise RuntimeError('Runtime exceeded: '+job.name)
    if datetime.fromisoformat(now())>=datetime.fromisoformat(run['next_status_after']):call(['.venv/bin/python',str(base/'p5-status-01.local.py'),job.name])
    run=json.loads((job/'run.json').read_text())
   if run['status'] in terminal:
    if not (job/'terminal-download-01.json').exists():call(['.venv/bin/python',str(base/'p5-terminal-download-01.local.py'),job.name])
    done.append(run['status'])
  if len(done)==2:
   if done!=['COMPLETE','COMPLETE']:meta.update(status='terminal-error-review-required');break
   command=['.venv-full/bin/python','scripts/collect_retrieval_public.py','--root','../../../Downloads/train+public_test','--gate-job','outputs/kaggle/v11-p-retrieval-a152-01','--score','outputs/kaggle/v11-p-retrieval-a152-01/score-01.json','--arm','main-mmr-quota','--output','outputs/submissions/pipeline-03-mmr-01']
   for job in jobs:command+=['--job',str(job)]
   call(command);meta.update(status='submission-validated-review-required');break
  time.sleep(30)
except BaseException as exc:
 meta.update(status='error',error=type(exc).__name__+': '+str(exc));raise
finally:
 meta['finished_at']=now();atomic_write(record,meta);lock.rmdir();print(json.dumps(meta),flush=True)
