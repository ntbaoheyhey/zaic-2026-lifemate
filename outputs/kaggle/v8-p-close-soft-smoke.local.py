import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, 'scripts')
sys.path.insert(0, 'src')
from autopilot_state import append_experiment, atomic_write, now, update_state
from cuda_gate_report import measured_report
from diagnose_runs import effective, paired_bootstrap
from kaggle_claims import edit_claims
from lifemate.data import read_jsonl

ident = 'v8-p-soft24-s20-01'
folder = Path('outputs/kaggle') / ident
reference = Path('outputs/kaggle/v7-c-asr2-a152-01')
root = Path('/Users/bao/Downloads/train+public_test')
candidate, cm = measured_report(folder / 'results', 'b1-fla', root, 'outputs/dev-ab.json', folder / 'run.json')
control, rm = measured_report(reference / 'results', 'b1-fla', root, 'outputs/dev-ab.json', reference / 'run.json')
assert candidate['operational_smoke_passed'] is True
for key in ['runtime', 'requirements_sha256', 'models_sha256']:
    assert candidate[key] == control[key], key
ids = {d['id'] for d in cm['metrics']['details']}
subset = {'details': [d for d in rm['metrics']['details'] if d['id'] in ids]}
traces = [d for d in read_jsonl(reference / 'results/b1-fla.traces.jsonl') if d['id'] in ids]
assert len(subset['details']) == len(traces) == 20
comparison = {
    'samples': 20,
    'control_score': 100 * sum(effective(d) for d in subset['details']) / 20,
    'control_timeouts': sum(bool(t['timed_out']) for t in traces),
    'control_p95_seconds': sorted(t['elapsed_seconds'] for t in traces)[18],
    'paired': paired_bootstrap(subset, cm['metrics']),
    'runtime_and_models_identical': True,
    'quality_decision_requires_152': True,
}
record = json.loads((folder / 'run.json').read_text())
stamp = now()
summary = {k: candidate[k] for k in ['id', 'samples', 'timeouts', 'execution_errors', 'zero_call_samples', 'p95_seconds', 'cuda_score_with_recorded_timeouts', 'provenance_verified', 'operational_smoke_passed']}
summary.update(
    partition='dev-A-audio-smoke20', platform='kaggle', gpu='Tesla T4 x2', dtype='float16',
    commit=record['source_commit'], completed_at=stamp, comparison=comparison,
    decision='operational-smoke-pass-proceed152', quality_gate_passed=False,
    reason='Soft24 is operationally valid with zero hard timeouts. Smoke quality is provisional; perform the predeclared full152 comparison before retention.',
    summary='research/lifemate/' + ident + '-summary.json',
)
credential = Path(json.loads(Path('kaggle/accounts.local.json').read_text())['acc3']).expanduser()
env = dict(os.environ, KAGGLE_CONFIG_DIR=str(credential), KAGGLE_API_TOKEN=(credential / 'access_token').read_text().strip())
response = subprocess.run([str(Path('~/.kaggle-venv/bin/kaggle').expanduser()), 'quota', '--format', 'json'], env=env, capture_output=True, text=True, timeout=55)
assert response.returncode == 0, 'Quota response unavailable; no state finalized'
remaining = float(next(v['remaining'] for v in json.loads(response.stdout) if v['resource'] == 'GPU').rstrip('h'))
log = folder / 'terminal-quota.local.json'
atomic_write(log, {'at': stamp, 'exit': response.returncode, 'stdout': response.stdout})
log.chmod(0o600)
state = json.loads(Path('outputs/autopilot-state.json').read_text())
job = next(j for j in state['kaggle_jobs'] if j['id'] == ident)
assert job['status'] == 'COMPLETE' and job['session'] == 'P'
summary['gpu_hours_consumed_quota_delta'] = round(job['gpu_hours_before'] - remaining, 2)
summary['gpu_hours_remaining_after'] = remaining
target = Path(summary['summary'])
assert not target.exists(), 'Preserve existing summary'
atomic_write(target, summary)
append_experiment('research/lifemate/experiments.jsonl', summary)
with edit_claims(handoff='research/lifemate/HANDOFF.md') as document:
    claim = next(c for c in document['claims'] if c['job'] == ident and c['account'] == 'acc3' and c['status'] == 'running')
    assert claim['session'] == 'P' and claim['last_remote_status'] == 'COMPLETE'
    claim.update(status='done', finished_at=stamp, summary=summary['summary'], gpu_hours_actual=summary['gpu_hours_consumed_quota_delta'], gpu_hours_measurement='CLI quota before/after, precision0.01h', gpu_hours_remaining_after=remaining)
def update(state):
    job = next(j for j in state['kaggle_jobs'] if j['id'] == ident)
    job.update(claim_status='done', journaled=True, finalized_at=stamp, summary=summary['summary'], next_status_after=None, results_verified=True)
    state['v8_P']['soft_deadline'] = 'smoke20-pass-awaiting-full152'
    for queued in state['queue']:
        if queued['id'] == 'v8-p-soft24-a152-01':
            queued.update(status='ready-for-account', smoke_summary=summary['summary'])
    return state
update_state('outputs/autopilot-state.json', update)
def cuda_update(state):
    state.setdefault('v8_P', {})['soft24_smoke20'] = {'status': 'PASS', 'summary': summary['summary'], 'samples': 20, 'timeouts': 0, 'next': 'full152', 'kept': False}
    return state
update_state('outputs/handoff/cuda.json', cuda_update)
full = Path('outputs/kaggle/v8-p-soft24-a152-01/run.json')
record = json.loads(full.read_text())
assert record['status'] == 'PREPARED-AWAITING-SMOKE'
record.update(status='PREPARED-NOT-PUSHED', smoke_summary=summary['summary'], smoke_verified_at=stamp)
atomic_write(full, record)
print(json.dumps(summary, ensure_ascii=False))
