"""Launch only after MMR's terminal decision and the following R turn."""
import hashlib
import json
import os
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from autopilot_state import atomic_write, now, update_state
from p11_reverse_fewshot import ReverseBank
from score_mac_retrieval import metadata, verify_pair

def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

base = Path('outputs/v11-p')
planpath = base / 'reverse-gold-supervised-plan-01.json'
plan = json.loads(planpath.read_text())
state = json.loads(Path('outputs/autopilot-state.json').read_text())
assert not state.get('p2_v5', state).get('user_paused')
gold = json.loads((base / 'v11-p-main-mmrquota-gold152-01.score.json').read_text())
if gold['decision'] == 'reject-gold':
    previous = 'v11-p-main-mmrquota-gold152-01'
else:
    assert gold['decision'] == 'advance-audio'
    audio = json.loads((base / 'v11-p-main-mmrquota-audio152-01.score.json').read_text())
    assert audio['decision'] == 'reject-audio', 'Qualified MMR has P3 priority'
    previous = 'v11-p-main-mmrquota-audio152-01'
prior = json.loads((base / (previous + '-supervisor/run.json')).read_text())
assert prior['status'] == 'complete' and prior['returncode'] == 0
last = json.loads(Path('outputs/handoff/mac-model.json').read_text())
if last['session'] == 'R':
    assert last['status'] == 'released'
    assert datetime.fromisoformat(last['finished_at']) > datetime.fromisoformat(prior['finished_at'])
else:
    assert last['session'] == 'P' and last['status'] == 'released' and last['job'] == prior['job']
    inactive = json.loads((base / 'r-inactive-before-next-screen-01.json').read_text())
    assert inactive['status'] == 'systemError' and inactive['R_local_worker_found'] is False
    age = (datetime.now().astimezone() - datetime.fromisoformat(inactive['checked_at'])).total_seconds()
    assert 0 <= age <= 120
    assert inactive['allowed_P_next_job'] == plan['job']

assert not Path('outputs/handoff/mac-model.lockdir').exists()
assert not Path('outputs/handoff/disk-cleanup.lockdir').exists()
assert shutil.disk_usage('.').free >= 120 * 2**30
control = Path(plan['qualification_control'])
mechanism = Path(plan['mechanism_control'])
cr, mr, dates, identity = verify_pair(control, mechanism, 'gold')
assert identity == 'main-bm25'
assert dates == {datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).date().isoformat()}
for name, expected in cr['source_sha256'].items():
    assert sha(Path('src/lifemate') / name) == expected, name
for name, expected in cr['models']['llm']['conversion']['output_sha256'].items():
    assert sha(Path(cr['config']['model']) / name) == expected, name
assert ReverseBank(cr['config']['fewshot_bank']).pin == plan['preflight']['pin']
assert sha('outputs/dev-ab.json') == cr['manifest_sha256'] == mr['manifest_sha256']
assert sha(Path(cr['config']['root']) / 'train/train.jsonl') == cr['dataset_sha256'] == mr['dataset_sha256']
scoreplan = json.loads((base / 'reverse-gold-scoring-plan-01.json').read_text())
assert '--mechanism-control' in scoreplan['command']
assert scoreplan['command'][scoreplan['command'].index('--mechanism-control') + 1] == str(mechanism)
output = base / (plan['job'] + '.jsonl')
supervisor = base / (plan['job'] + '-supervisor')
assert not output.exists() and not output.with_suffix('.run.json').exists() and not supervisor.exists()
receipt = base / 'reverse-gold-launch-02.json'
assert not receipt.exists()
record = {'time': now(), 'job': plan['job'], 'plan_sha256': sha(planpath),
          'status': 'verified-not-launched', 'free_gib': round(shutil.disk_usage('.').free/2**30, 2),
          'source_files_verified': len(cr['source_sha256']), 'same_day_controls': True,
          'model_bank_data_policy_verified': True, 'previous_Mac_job': last['job'], 'R_scheduling_status': last['session'], 'prior_P': previous,
          'control_run_sha256': sha(control.with_suffix('.run.json')),
          'mechanism_run_sha256': sha(mechanism.with_suffix('.run.json'))}
atomic_write(receipt, record)
with (base / 'reverse-gold-launch-02.log').open('x') as log:
    child = subprocess.Popen(plan['supervisor_command'], env={**os.environ, **plan['environment']},
                             stdout=log, stderr=subprocess.STDOUT,
                             start_new_session=True, stdin=subprocess.DEVNULL)
record.update(status='supervisor-started', supervisor_pid=child.pid)
atomic_write(receipt, record)
time.sleep(1)
assert child.poll() is None
running = json.loads((supervisor / 'run.json').read_text())
assert running['status'] == 'running'
record.update(worker_pid=running['worker_pid'], deadline=running['deadline'])
atomic_write(receipt, record)
def advance(s):
    s['next_step'] = 'Score terminal152 reverse gold vs same-day BM25 and E5. Audio only if frozen gates pass; R owns next Mac.'
    s['p2_v5']['phase'] = 'v11-research-reverse-gold'
    s['p2_v5']['last_job'] = record
    return s
update_state('outputs/autopilot-state.json', advance)
print(json.dumps(record))
