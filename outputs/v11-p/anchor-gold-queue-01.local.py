import hashlib,json,os,shutil,subprocess,sys,time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
sys.path[:0]=['src','scripts']
from autopilot_state import atomic_write,now
from p11_fewshot_policy import PolicyBank
plan_path=Path('outputs/v11-p/anchor-gold-supervised-plan-01.json')
plan=json.loads(plan_path.read_text())
state_path=Path('outputs/v11-p/anchor-gold-queue-01.json')
preflight=next(x for x in json.loads(Path('outputs/v11-p/p2-policies-cli-preflight-01.json').read_text())['results'] if x['arm']=='anchor')
def sha(path):
 with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def guard():
 state=json.loads(Path('outputs/autopilot-state.json').read_text())
 if state.get('user_paused'):raise RuntimeError('User paused')
 if sha(plan_path)!=preflight['plan_sha256']:raise RuntimeError('Frozen plan changed')
def verify():
 guard()
 assert shutil.disk_usage('.').free>=120*2**30
 cp=Path(plan['control']);cr=json.loads(cp.with_suffix('.run.json').read_text())
 assert cr['status']=='complete' and cr['samples']==152 and not cr['config']['asr_model']
 today=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).date()
 assert datetime.fromisoformat(cr['created_at']).astimezone(ZoneInfo('Asia/Ho_Chi_Minh')).date()==today
 for name,expected in cr['source_sha256'].items():assert sha(Path('src/lifemate')/name)==expected,name
 for name,expected in cr['models']['llm']['conversion']['output_sha256'].items():assert sha(Path(cr['config']['model'])/name)==expected,name
 assert sha('outputs/dev-ab.json')==cr['manifest_sha256']
 assert sha(Path(cr['config']['root'])/'train/train.jsonl')==cr['dataset_sha256']
 bank=PolicyBank('outputs/e5-fewshot-bank-v4-02',policy='anchor')
 assert bank.pin==preflight['pin']
 out=Path(plan['command'][plan['command'].index('--output')+1])
 assert not out.exists() and not out.with_suffix('.run.json').exists()
 assert not Path('outputs/v11-p/'+plan['job']+'-supervisor').exists()
 return {'same_day':str(today),'source_files':len(cr['source_sha256']),'model_sha256':True,'bank_policy_sha256':True,'free_gib':round(shutil.disk_usage('.').free/2**30,2),'control_prediction_sha256':sha(cp)}
def prerequisite():
 r=Path('outputs/v11-r3-pilot64-part3-01-supervisor/run.json')
 score=Path('outputs/v11-p/v11-p-main-quota-audio152-01.score.json')
 if not r.exists() or not score.exists():return False
 rr=json.loads(r.read_text());sr=json.loads(score.read_text())
 if rr['status']=='failed':raise RuntimeError('Rpart3 failed; resolve handoff before starting')
 if rr['status']!='complete':return False
 assert rr['returncode']==0 and sr['source_verified'] and sr['scores']['candidate']['samples']==152
 last=json.loads(Path('outputs/handoff/mac-model.json').read_text())
 assert last['job']=='v11-r3-pilot64-part3-01' and last['status']=='released'
 return True
if '--check-only' in sys.argv:
 print(json.dumps(verify()));sys.exit()
assert not state_path.exists()
record={'job':plan['job'],'status':'waiting-for-Rpart3','queue_pid':os.getpid(),'created_at':now(),'plan_sha256':preflight['plan_sha256'],'wait_budget_seconds':3600,'worker_budget_seconds':6900}
atomic_write(state_path,record)
try:
 start=time.monotonic()
 while Path('outputs/handoff/mac-model.lockdir').exists() or not prerequisite():
  guard()
  if time.monotonic()-start>3600:raise TimeoutError('Rpart3 wait budget exhausted; no model started')
  time.sleep(10)
 record['preflight']=verify()
 assert prerequisite()
 with Path('outputs/v11-p/anchor-gold-queue-01.log').open('x') as log:
  worker=subprocess.Popen(plan['supervisor_command'],env={**os.environ,**plan['environment']},stdout=log,stderr=subprocess.STDOUT)
  record.update(status='supervisor-started',supervisor_pid=worker.pid,launched_at=now());atomic_write(state_path,record)
  code=worker.wait()
 record.update(status='complete' if code==0 else 'failed',returncode=code)
except BaseException as exc:
 record.update(status='failed',error_type=type(exc).__name__,error=str(exc));raise
finally:
 record['finished_at']=now();atomic_write(state_path,record)
print(json.dumps(record),flush=True)
