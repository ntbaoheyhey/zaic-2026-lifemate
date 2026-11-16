import hashlib,json,os,subprocess,sys,time
from pathlib import Path
sys.path[:0]=['src','scripts']
from lifemate.run_io import atomic_json,timestamp
plan_path=Path('outputs/v11-p/bm25-audio-supervised-plan-02.json')
plan=json.loads(plan_path.read_text())
state_path=Path('outputs/v11-p/bm25-audio-queue-01.json')
state={'job':plan['job'],'status':'waiting-for-shared-mac-lock','created_at':timestamp(),'queue_pid':os.getpid(),'plan':str(plan_path),'plan_sha256':hashlib.sha256(plan_path.read_bytes()).hexdigest(),'wait_budget_seconds':2700,'worker_budget_seconds':6900}
with state_path.open('x') as f:json.dump(state,f)
try:
 started=time.monotonic();lock=Path('outputs/handoff/mac-model.lockdir')
 while lock.exists():
  if time.monotonic()-started>2700:raise TimeoutError('Queue wait budget reached; no model started')
  time.sleep(10)
 control=json.loads(Path(plan['control']).with_suffix('.run.json').read_text())
 assert control['status']=='complete' and control['samples']==152
 for name,expected in control['source_sha256'].items():
  assert hashlib.sha256((Path('src/lifemate')/name).read_bytes()).hexdigest()==expected,('Source changed',name)
 for flag in ['--output']:
  assert not Path(plan['command'][plan['command'].index(flag)+1]).exists()
 assert not Path(plan['supervisor_command'][plan['supervisor_command'].index('--output')+1]).exists()
 assert hashlib.sha256(plan_path.read_bytes()).hexdigest()==state['plan_sha256']
 env={**os.environ,**plan['environment']}
 with Path('outputs/v11-p/bm25-audio-queue-01.log').open('x') as log:
  worker=subprocess.Popen(plan['supervisor_command'],env=env,stdout=log,stderr=subprocess.STDOUT)
  state.update(status='supervisor-started',supervisor_pid=worker.pid,launched_at=timestamp());atomic_json(state_path,state)
  returncode=worker.wait()
 state.update(status='complete' if returncode==0 else 'failed',returncode=returncode,finished_at=timestamp())
except BaseException as error:
 state.update(status='failed',error_type=type(error).__name__,error=str(error),finished_at=timestamp())
 raise
finally:atomic_json(state_path,state)
print(json.dumps(state),flush=True)
