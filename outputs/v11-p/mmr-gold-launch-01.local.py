import hashlib, json, os, shutil, subprocess, time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from autopilot_state import atomic_write, now, update_state
from lifemate.fewshot import FewShotBank
from p11_mmr_quota import MMRQuotaBank

def sha(path):
    with Path(path).open('rb') as f: return hashlib.file_digest(f, 'sha256').hexdigest()

root = Path('outputs/v11-p')
planpath = root / 'mmrquota-gold-supervised-plan-01.json'
plan = json.loads(planpath.read_text())
refresh = json.loads((root / 'mmr-gold-refresh-01.json').read_text())
assert sha(planpath) == refresh['plan_sha256']
state = json.loads(Path('outputs/autopilot-state.json').read_text())
assert not state.get('p2_v5', state).get('user_paused')
repair = json.loads((root / 'v11-p-main-repair-gold152-01.score.json').read_text())
assert repair['decision'] == 'reject-gold', 'Repair has priority if it advances'
repair_run = json.loads((root / 'v11-p-main-repair-gold152-01-supervisor/run.json').read_text())
assert repair_run['status'] == 'complete' and repair_run['returncode'] == 0
last = json.loads(Path('outputs/handoff/mac-model.json').read_text())
assert last['session'] == 'R' and last['status'] == 'released' and last['returncode'] == 0
assert datetime.fromisoformat(last['finished_at']) > datetime.fromisoformat(repair_run['finished_at']), 'R owns the next turn after repair'
assert not Path('outputs/handoff/mac-model.lockdir').exists()
assert not Path('outputs/handoff/disk-cleanup.lockdir').exists()
assert shutil.disk_usage('.').free >= 120 * 2**30
control = Path(plan['control']); cr = json.loads(control.with_suffix('.run.json').read_text())
assert sha(control.with_suffix('.run.json')) == refresh['control_run_sha256']
assert cr['status'] == 'complete' and cr['samples'] == 152
assert datetime.fromisoformat(cr['created_at']).astimezone(ZoneInfo('Asia/Ho_Chi_Minh')).date() == datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).date()
for name, expected in cr['source_sha256'].items():
    assert sha(Path('src/lifemate') / name) == expected, name
for name, expected in cr['models']['llm']['conversion']['output_sha256'].items():
    assert sha(Path(cr['config']['model']) / name) == expected, name
assert FewShotBank(cr['config']['fewshot_bank']).pin == cr['config']['fewshot_provenance']
assert MMRQuotaBank(cr['config']['fewshot_bank']).pin == plan['fewshot_provenance']
assert sha('outputs/dev-ab.json') == cr['manifest_sha256']
assert sha(Path(cr['config']['root']) / 'train/train.jsonl') == cr['dataset_sha256']
for name in ['bm25-audio152-02', 'quota-audio152-01', 'anchor-audio152-01']:
    assert json.loads((root / ('v11-p-main-' + name + '.score.json')).read_text())['decision'] == 'reject-audio'
output = root / (plan['job'] + '.jsonl'); supervisor = root / (plan['job'] + '-supervisor')
assert not output.exists() and not output.with_suffix('.run.json').exists() and not supervisor.exists()
receipt = root / 'mmr-gold-launch-01.json'; assert not receipt.exists()
record = {'time': now(), 'job': plan['job'], 'plan_sha256': sha(planpath), 'status': 'verified-not-launched', 'free_gib': round(shutil.disk_usage('.').free/2**30, 2), 'source_files_verified': len(cr['source_sha256']), 'same_day_control': True, 'model_bank_data_policy_verified': True, 'after_R': last['job'], 'repair_decision': repair['decision']}
atomic_write(receipt, record)
with (root / 'mmr-gold-launch-01.log').open('x') as log:
    child = subprocess.Popen(plan['supervisor_command'], env={**os.environ, **plan['environment']}, stdout=log, stderr=subprocess.STDOUT, start_new_session=True, stdin=subprocess.DEVNULL)
record.update(status='supervisor-started', supervisor_pid=child.pid); atomic_write(receipt, record)
time.sleep(1)
assert child.poll() is None
running = json.loads((supervisor / 'run.json').read_text()); assert running['status'] == 'running'
record.update(worker_pid=running['worker_pid'], deadline=running['deadline']); atomic_write(receipt, record)
def advance(s):
    s['next_step'] = 'Score complete152 frozen MMRquota gold versus same-day mainE5; audio only if delta>=1. R owns next Mac after this run.'
    s['p2_v5']['phase'] = 'v11-research-MMR-gold'; s['p2_v5']['last_job'] = record
    return s
update_state('outputs/autopilot-state.json', advance)
print(json.dumps(record))
