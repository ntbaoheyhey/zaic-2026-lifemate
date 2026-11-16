import hashlib,json,os,shutil,subprocess,time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from autopilot_state import atomic_write,now,update_state
from score_mac_retrieval import metadata
from p11_mmr_quota import MMRQuotaBank
def sha(path):
 with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
base=Path('outputs/v11-p')
planpath=base/'mmrquota-audio-supervised-plan-01.json'
plan=json.loads(planpath.read_text())
state=json.loads(Path('outputs/autopilot-state.json').read_text())
assert not state.get('p2_v5',state).get('user_paused')
gold=json.loads(Path(plan['gold_gate']).read_text())
assert gold['decision']=='advance-audio' and gold['gold_to_audio_pass']
assert gold['paired']['delta_points']>=1 and gold['source_verified']
gpath=Path(gold['candidate'])
assert sha(gpath)==gold['prediction_sha256']['candidate']
assert sha(gpath.with_suffix('.run.json'))==gold['run_sha256']['candidate']
gr,gd=metadata(gpath)
cr,cd=metadata(Path(plan['control']))
assert gd==cd=={datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).date().isoformat()}
assert cr['source_sha256']==gr['source_sha256'] and cr['models']['llm']==gr['models']['llm']
last=json.loads(Path('outputs/handoff/mac-model.json').read_text())
prior=json.loads((base/'v11-p-main-mmrquota-gold152-01-supervisor/run.json').read_text())
assert prior['status']=='complete' and prior['returncode']==0
if last['session']=='R':
 assert last['status']=='released'
 assert datetime.fromisoformat(last['finished_at'])>datetime.fromisoformat(prior['finished_at'])
else:
 assert last['session']=='P' and last['status']=='released' and last['job']==prior['job']
 inactive=json.loads((base/'r-inactive-before-next-screen-01.json').read_text())
 assert inactive['status']=='systemError' and inactive['R_local_worker_found'] is False
 age=(datetime.now().astimezone()-datetime.fromisoformat(inactive['checked_at'])).total_seconds()
 assert 0<=age<=120,'Refresh inactiveR snapshot immediately before launch'
 assert inactive['allowed_P_next_job']==plan['job']

assert not Path('outputs/handoff/mac-model.lockdir').exists()
assert not Path('outputs/handoff/disk-cleanup.lockdir').exists()
assert shutil.disk_usage('.').free>=120*2**30
for name,expected in cr['source_sha256'].items():assert sha(Path('src/lifemate')/name)==expected,name
for field,kind in [('model','llm'),('asr_model','asr')]:
 for name,expected in cr['models'][kind]['conversion']['output_sha256'].items():
  assert sha(Path(cr['config'][field])/name)==expected,(kind,name)
assert MMRQuotaBank(cr['config']['fewshot_bank']).pin==plan['fewshot_provenance']==gr['config']['fewshot_provenance']
assert sha('outputs/dev-ab.json')==gr['manifest_sha256']
assert sha(Path(gr['config']['root'])/'train/train.jsonl')==gr['dataset_sha256']
output=base/(plan['job']+'.jsonl');supervisor=base/(plan['job']+'-supervisor')
assert not output.exists() and not output.with_suffix('.run.json').exists() and not supervisor.exists()
receipt=base/'mmr-audio-launch-02.json';assert not receipt.exists()
record={'time':now(),'job':plan['job'],'plan_sha256':sha(planpath),'status':'verified-not-launched','gold_delta':gold['paired']['delta_points'],'free_gib':round(shutil.disk_usage('.').free/2**30,2),'source_files_verified':len(cr['source_sha256']),'same_day_control':True,'model_asr_bank_data_policy_verified':True,'previous_Mac_job':last['job'],'R_scheduling_status':last['session'],'scheduling_exception':'verified inactive R; shared lock required; R retains next runnable turn' if last['session']!='R' else None}
atomic_write(receipt,record)
with (base/'mmr-audio-launch-02.log').open('x') as log:
 child=subprocess.Popen(plan['supervisor_command'],env={**os.environ,**plan['environment']},stdout=log,stderr=subprocess.STDOUT,start_new_session=True,stdin=subprocess.DEVNULL)
record.update(status='supervisor-started',supervisor_pid=child.pid);atomic_write(receipt,record)
time.sleep(1)
assert child.poll() is None
running=json.loads((supervisor/'run.json').read_text());assert running['status']=='running'
record.update(worker_pid=running['worker_pid'],deadline=running['deadline']);atomic_write(receipt,record)
def advance(s):
 s['next_step']='Score complete152 MMRquota audio vs same-day mainE5; Kaggle only after frozen gain/CI/empty gates; R owns next Mac.'
 s['p2_v5']['phase']='v11-research-MMR-audio';s['p2_v5']['last_job']=record
 return s
update_state('outputs/autopilot-state.json',advance)
print(json.dumps(record))
