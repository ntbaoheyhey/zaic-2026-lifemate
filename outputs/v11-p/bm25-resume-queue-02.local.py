import hashlib,json,os,subprocess,sys,time
from pathlib import Path
sys.path[:0]=['src','scripts']
from autopilot_state import atomic_write,update_state,now
plan_path=Path('outputs/v11-p/bm25-audio-resume-plan-02.json');plan=json.loads(plan_path.read_text())
state_path=Path('outputs/v11-p/bm25-resume-queue-02.json');assert not state_path.exists()
record={'job':plan['job'],'status':'waiting-for-R-lock','queue_pid':os.getpid(),'created_at':now(),'plan_sha256':hashlib.sha256(plan_path.read_bytes()).hexdigest(),'wait_budget_seconds':2700,'worker_budget_seconds':2700}
atomic_write(state_path,record)
def guard():
 state=json.loads(Path('outputs/autopilot-state.json').read_text())
 if state.get('user_paused'):raise RuntimeError('User paused; do not start model')
 if hashlib.sha256(plan_path.read_bytes()).hexdigest()!=record['plan_sha256']:raise RuntimeError('Plan changed')
try:
 start=time.monotonic()
 while Path('outputs/handoff/mac-model.lockdir').exists():
  guard()
  if time.monotonic()-start>2700:raise TimeoutError('R-lock wait budget exhausted; no model started')
  time.sleep(10)
 guard()
 previous=json.loads(Path('outputs/v11-p/v11-p-main-bm25-audio152-01.run.json').read_text())
 for name,expected in previous['source_sha256'].items():assert hashlib.sha256((Path('src/lifemate')/name).read_bytes()).hexdigest()==expected
 assert not Path(plan['remaining']).exists()
 with Path('outputs/v11-p/bm25-resume-queue-02.log').open('x') as log:
  worker=subprocess.Popen(plan['supervisor_command'],env={**os.environ,**plan['environment']},stdout=log,stderr=subprocess.STDOUT)
  record.update(status='supervisor-started',supervisor_pid=worker.pid,launched_at=now());atomic_write(state_path,record)
  code=worker.wait()
 record.update(status='complete' if code==0 else 'failed',returncode=code)
except BaseException as exc:
 record.update(status='failed',error_type=type(exc).__name__,error=str(exc));raise
finally:
 record['finished_at']=now();atomic_write(state_path,record)
print(json.dumps(record),flush=True)
