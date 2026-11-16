import hashlib,json,os,shutil,subprocess,sys,time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
sys.path[:0]=['src','scripts']
from autopilot_state import atomic_write,now
from p11_fewshot_policy import PolicyBank
plan_path=Path('outputs/v11-p/anchor-audio-supervised-plan-01.json')
plan=json.loads(plan_path.read_text())
state_path=Path('outputs/v11-p/anchor-audio-queue-01.json')
def sha(path):
 with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
expected_plan=sha(plan_path)
def guard():
 state=json.loads(Path('outputs/autopilot-state.json').read_text())
 if state.get('user_paused'):raise RuntimeError('User paused')
 if sha(plan_path)!=expected_plan:raise RuntimeError('Plan changed')
def verify():
 guard()
 assert shutil.disk_usage('.').free>=120*2**30
 gold=json.loads(Path(plan['gold_gate']).read_text())
 assert gold['gold_to_audio_pass'] and gold['paired']['delta_points']>=1
 assert gold['scores']['candidate']['samples']==152 and gold['source_verified']
 gp=Path(gold['candidate'])
 assert sha(gp)==gold['prediction_sha256']['candidate']
 assert sha(gp.with_suffix('.run.json'))==gold['run_sha256']['candidate']
 gr=json.loads(gp.with_suffix('.run.json').read_text())
 cp=Path(plan['control']);cr=json.loads(cp.with_suffix('.run.json').read_text())
 assert cr['status']=='complete' and cr['samples']==152
 assert cr['source_sha256']==gr['source_sha256']
 assert cr['models']['llm']==gr['models']['llm']
 today=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).date()
 for name,expected in zip(cr['parts'],cr['part_hashes'],strict=True):
  p=Path(name);assert sha(p)==expected
  part=json.loads(p.with_suffix('.run.json').read_text())
  assert part['status']=='complete' and part['source_sha256']==cr['source_sha256'] and part['models']==cr['models']
  assert datetime.fromisoformat(part['created_at']).astimezone(ZoneInfo('Asia/Ho_Chi_Minh')).date()==today
 assert datetime.fromisoformat(gr['created_at']).astimezone(ZoneInfo('Asia/Ho_Chi_Minh')).date()==today
 for name,expected in cr['source_sha256'].items():assert sha(Path('src/lifemate')/name)==expected,name
 for field,kind in [('model','llm'),('asr_model','asr')]:
  for name,expected in cr['models'][kind]['conversion']['output_sha256'].items():
   assert sha(Path(cr['config'][field])/name)==expected,(kind,name)
 assert sha('outputs/dev-ab.json')==gr['manifest_sha256']
 assert sha(Path(gr['config']['root'])/'train/train.jsonl')==gr['dataset_sha256']
 bank=PolicyBank('outputs/e5-fewshot-bank-v4-02',policy='anchor')
 assert bank.pin==gr['config']['fewshot_provenance']
 out=Path(plan['command'][plan['command'].index('--output')+1])
 assert not out.exists() and not out.with_suffix('.run.json').exists()
 assert not Path('outputs/v11-p/'+plan['job']+'-supervisor').exists()
 return {'same_day':str(today),'source_files':len(cr['source_sha256']),'model_asr_sha256':True,'bank_calibration_sha256':True,'free_gib':round(shutil.disk_usage('.').free/2**30,2),'gold_delta':gold['paired']['delta_points']}
if '--check-only' in sys.argv:
 print(json.dumps(verify()));sys.exit()
assert not state_path.exists()
record={'job':plan['job'],'status':'waiting-for-R7first','queue_pid':os.getpid(),'created_at':now(),'plan_sha256':expected_plan,'wait_budget_seconds':3600,'worker_budget_seconds':6900}
atomic_write(state_path,record)
try:
 start=time.monotonic()
 while Path('outputs/handoff/mac-model.lockdir').exists() or json.loads(Path('outputs/v11-r7-l16-t32-blanket-01-supervisor/run.json').read_text())['status'] not in ('complete','failed'):
  guard()
  if time.monotonic()-start>3600:raise TimeoutError('R7first wait budget exhausted; no model started')
  time.sleep(10)
 record['preflight']=verify()
 last=json.loads(Path('outputs/handoff/mac-model.json').read_text())
 assert last['job']=='v11-r7-l16-t32-blanket-01' and last['status']=='released', 'R7 slot handoff changed; stop and coordinate'
 with Path('outputs/v11-p/anchor-audio-queue-01.log').open('x') as log:
  worker=subprocess.Popen(plan['supervisor_command'],env={**os.environ,**plan['environment']},stdout=log,stderr=subprocess.STDOUT)
  record.update(status='supervisor-started',supervisor_pid=worker.pid,launched_at=now());atomic_write(state_path,record)
  code=worker.wait()
 record.update(status='complete' if code==0 else 'failed',returncode=code)
except BaseException as exc:
 record.update(status='failed',error_type=type(exc).__name__,error=str(exc));raise
finally:
 record['finished_at']=now();atomic_write(state_path,record)
print(json.dumps(record),flush=True)
