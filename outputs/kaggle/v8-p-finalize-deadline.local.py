import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

sys.path[:0] = ['outputs/kaggle/v8-p-reporter-58807ce/scripts', 'outputs/kaggle/v8-p-reporter-58807ce/src']
from autopilot_state import append_experiment, atomic_write, now, update_state
from cuda_gate_report import report
from kaggle_claims import edit_claims
from lifemate.data import read_jsonl

ident = sys.argv[1]
assert ident in {'v8-p-soft24-a152-01', 'v8-p-fla-soft275-a152-01'}
root = Path('outputs/kaggle') / ident
state = json.loads(Path('outputs/autopilot-state.json').read_text())
job = next(j for j in state['kaggle_jobs'] if j['id'] == ident)
assert job['session'] == 'P' and job['status'] == 'COMPLETE' and not job.get('journaled')
target = Path('research/lifemate') / (ident + '-summary.json')
assert not target.exists()
assert not any(json.loads(row)['id'] == ident for row in Path('research/lifemate/experiments.jsonl').read_text().splitlines())
control = Path('outputs/kaggle/v7-c-asr2-a152-01')
measured = report(root / 'results', 'b1-fla', '/Users/bao/Downloads/train+public_test', 'outputs/dev-ab.json', root / 'run.json', control / 'results', control / 'run.json')
assert measured['latency']['checks']['soft_deadline_no_score_regression'] == (measured['latency']['paired']['delta_points'] >= 0)
record = json.loads((root / 'run.json').read_text())
passed = measured['latency']['passed']
summary = {k: measured[k] for k in ['id', 'samples', 'timeouts', 'execution_errors', 'zero_call_samples', 'p50_seconds', 'p95_seconds', 'cuda_score_with_recorded_timeouts', 'provenance_verified', 'latency', 'gate']}
summary.update(partition='dev-A-audio', platform='kaggle', gpu='Tesla T4 x2', dtype='float16', commit=record['source_commit'], soft_deadline_seconds=measured['configuration']['soft_deadline_seconds'], completed_at=now(), summary=str(target), decision='eligible-latency-candidate' if passed else 'discard-soft-deadline-regression-or-no-gain', best_updated=False, reporter_commit='58807ce', reason='Paired full152 with the frozen original control; require nonnegative mean score plus all latency guards. Grader A30 is faster than T4 per user; no A30 measurement or extrapolation.')
summary['stop_reasons'] = dict(Counter(t.get('stop_reason', 'unrecorded') for t in read_jsonl(root / 'results/b1-fla.traces.jsonl')))
credential = Path(json.loads(Path('kaggle/accounts.local.json').read_text())[job['account']]).expanduser()
env = dict(os.environ, KAGGLE_CONFIG_DIR=str(credential), KAGGLE_API_TOKEN=(credential / 'access_token').read_text().strip())
quota = subprocess.run([str(Path('~/.kaggle-venv/bin/kaggle').expanduser()), 'quota', '--format', 'json'], env=env, capture_output=True, text=True, timeout=55)
assert quota.returncode == 0, 'Quota unavailable: evidence not finalized; preserve claim'
remaining = float(next(v['remaining'] for v in json.loads(quota.stdout) if v['resource'] == 'GPU').rstrip('h'))
summary.update(gpu_hours_consumed_quota_delta=round(job['gpu_hours_before'] - remaining, 2), gpu_hours_remaining_after=remaining)
log = root / 'terminal-quota.local.json'
assert not log.exists()
atomic_write(log, {'at': now(), 'exit': quota.returncode, 'stdout': quota.stdout})
log.chmod(0o600)
atomic_write(root / 'full-paired-report.local.json', measured)
atomic_write(target, summary)
append_experiment('research/lifemate/experiments.jsonl', summary)
with edit_claims(handoff='research/lifemate/HANDOFF.md') as document:
    claim = next(c for c in document['claims'] if c['job'] == ident and c['account'] == job['account'] and c['status'] == 'running')
    assert claim['session'] == 'P' and claim['last_remote_status'] == 'COMPLETE'
    claim.update(status='done', finished_at=summary['completed_at'], summary=str(target), gpu_hours_actual=summary['gpu_hours_consumed_quota_delta'], gpu_hours_measurement='CLI quota before/after, precision0.01h', gpu_hours_remaining_after=remaining)
def update(current):
    entry = next(j for j in current['kaggle_jobs'] if j['id'] == ident)
    entry.update(claim_status='done', journaled=True, finalized_at=summary['completed_at'], summary=str(target), next_status_after=None, results_verified=True, gpu_hours_remaining_after=remaining, gpu_hours_consumed_quota_delta=summary['gpu_hours_consumed_quota_delta'])
    for queued in current['queue']:
        if queued['id'] == ident:
            queued.update(status='evaluated', summary=str(target), decision=summary['decision'])
    if ident == 'v8-p-fla-soft275-a152-01':
        current['v8_P']['priority_combination'].update(status='evaluated', summary=str(target), decision=summary['decision'])
    else:
        current['v8_P']['soft_deadline'] = summary['decision'] + '-' + ident
    return current
update_state('outputs/autopilot-state.json', update)
def cuda_update(current):
    current.setdefault('v8_P', {})[ident] = {'summary': str(target), 'samples': 152, 'timeouts': summary['timeouts'], 'score': summary['cuda_score_with_recorded_timeouts'], 'latency_passed': passed, 'kept': False, 'decision': summary['decision']}
    return current
update_state('outputs/handoff/cuda.json', cuda_update)
print(json.dumps({k: summary[k] for k in ['id', 'samples', 'cuda_score_with_recorded_timeouts', 'timeouts', 'p95_seconds', 'zero_call_samples', 'decision', 'latency', 'gate', 'gpu_hours_consumed_quota_delta']}, ensure_ascii=False))
