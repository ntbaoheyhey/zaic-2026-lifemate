import hashlib,json,os,shutil,subprocess,time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from autopilot_state import atomic_write,now,update_state
from lifemate.fewshot import FewShotBank

def sha(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
planpath=Path('outputs/v11-p/repair-gold-supervised-plan-01.json');plan=json.loads(planpath.read_text())
state=json.loads(Path('outputs/autopilot-state.json').read_text());assert not state.get('p2_v5',state).get('user_paused')
assert shutil.disk_usage('.').free>=120*2**30
last=json.loads(Path('outputs/handoff/mac-model.json').read_text());assert last['job']=='v11-r7-l16-t32-frozen-prefix-01' and last['status']=='released' and last['returncode']==0
assert not Path('outputs/handoff/mac-model.lockdir').exists()
control=Path(plan['control']);cr=json.loads(control.with_suffix('.run.json').read_text())
assert sha(control.with_suffix('.run.json'))==plan['control_run_sha256']
assert cr['status']=='complete' and cr['samples']==152
assert datetime.fromisoformat(cr['created_at']).astimezone(ZoneInfo('Asia/Ho_Chi_Minh')).date()==datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).date()
for name,expected in cr['source_sha256'].items():assert sha(Path('src/lifemate')/name)==expected,name
for name,expected in cr['models']['llm']['conversion']['output_sha256'].items():assert sha(Path(cr['config']['model'])/name)==expected,name
assert FewShotBank(cr['config']['fewshot_bank']).pin==cr['config']['fewshot_provenance']
assert sha('outputs/dev-ab.json')==cr['manifest_sha256']
assert sha(Path(cr['config']['root'])/'train/train.jsonl')==cr['dataset_sha256']
assert sha('research/lifemate/v8-r34-rules.json')==plan['rules_sha256']
for name in ['bm25-audio152-02','quota-audio152-01','anchor-audio152-01']:
    report=json.loads(Path('outputs/v11-p/v11-p-main-'+name+'.score.json').read_text());assert report['decision']=='reject-audio'
output=Path('outputs/v11-p/'+plan['job']+'.jsonl');supervisor=Path('outputs/v11-p/'+plan['job']+'-supervisor')
assert not output.exists() and not output.with_suffix('.run.json').exists() and not supervisor.exists()
record={'time':now(),'job':plan['job'],'plan_sha256':sha(planpath),'status':'verified-not-launched','free_gib':round(shutil.disk_usage('.').free/2**30,2),'source_files_verified':len(cr['source_sha256']),'same_day_control':True,'model_bank_data_rules_verified':True,'after_R':last['job']}
path=Path('outputs/v11-p/repair-gold-launch-01.json');assert not path.exists();atomic_write(path,record)
with Path('outputs/v11-p/repair-gold-launch-01.log').open('x') as log:
    child=subprocess.Popen(plan['supervisor_command'],env={**os.environ,**plan['environment']},stdout=log,stderr=subprocess.STDOUT,start_new_session=True,stdin=subprocess.DEVNULL)
record.update(status='supervisor-started',supervisor_pid=child.pid);atomic_write(path,record)
time.sleep(1)
assert child.poll() is None
running=json.loads((supervisor/'run.json').read_text());assert running['status']=='running' and running['job']==plan['job']
record.update(worker_pid=running['worker_pid'],deadline=running['deadline']);atomic_write(path,record)
def advance(s):
    s['next_step']='Score complete152 P4repair gold against frozen same-day mainE5; then audio only if delta>=1. P2all3audio rejected; no Kaggle. R owns next Mac slot after repair.'
    s['p2_v5']['phase']='v11-P4-repair-gold';s['p2_v5']['last_job']=record
    return s
update_state('outputs/autopilot-state.json',advance)
print(json.dumps(record))
