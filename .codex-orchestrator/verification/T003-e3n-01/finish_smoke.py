import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, 'scripts')
from autopilot_state import append_experiment, atomic_write, now, update_state
from launch_job import active
from lifemate.data import select_rows
from lifemate.run_io import atomic_bytes, read_prefix

base = Path('.codex-orchestrator/verification/T003-e3n-01')
read = lambda path: json.loads(Path(path).read_text())
sha = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
plan = read('research/lifemate/e3n-experiment-plan.json')
state = read('outputs/autopilot-state.json')
meta = read('outputs/e3n-smoke-01.run.json')
control = read('outputs/e1-native-dev-a-gold-01.run.json')
assert not state['running_jobs'] and not any(active(j) for j in state['running_jobs'])
assert state['last_job']['id'] == 'E3n-smoke-01' and state['last_job']['returncode'] == 0
assert meta['status'] == 'complete' and meta['samples'] == 10
assert all(sha(p) == digest for p, digest in plan['source_sha256'].items())
assert meta['source_sha256'] == {Path(p).name:v for p,v in plan['source_sha256'].items()}
assert all(sha(p) == digest for p, digest in plan['data_sha256'].items())
defaults = dict(ask_continues=False, recheck_empty_done=False, compact_tool_spec=False, normalize_arguments=False, ask_policy_fix=False)
reference = {**defaults, **control['config']}
changed = {k for k in reference.keys() | meta['config'].keys() if reference.get(k) != meta['config'].get(k)}
assert changed == {'manifest', 'output', 'recheck_empty_done'}, changed
ids = [r['id'] for r in select_rows(Path(meta['config']['root']), 'train', meta['config']['manifest'], 'dev-A')]
pred = read_prefix('outputs/e3n-smoke-01.jsonl', ids, prediction=True)
trace = read_prefix('outputs/e3n-smoke-01.traces.jsonl', ids)
assert len(ids) == len(pred) == len(trace) == 10
assert all([e['executed'] for e in t['trace'] if 'executed' in e] == p['tool_calls'] and t['executed_call_count'] == len(p['tool_calls']) for p,t in zip(pred,trace))
errors = sum(bool(t['execution_error']) for t in trace)
backend_errors = sum(t['stop_reason'] == 'backend_error' for t in trace)
assert errors == backend_errors == 0, (errors, backend_errors)
assert state['dev_b_uses'] == 1 and state['validation_uses'] == 0
report_path = 'research/lifemate/e3n-smoke-01.json'
assert not Path(report_path).exists()
report = {'id': 'E3n-smoke-01', 'at': now(), 'samples': 10, 'timeouts': sum(bool(t['timed_out']) for t in trace), 'execution_errors': errors, 'backend_errors': backend_errors, 'decision': 'crash-smoke-pass', 'quality_claim': False, 'actual_calls_match': True, 'source_unchanged': True, 'only_policy_change': 'recheck_empty_done', 'elapsed_seconds': state['last_job']['elapsed_seconds'], 'provenance': {p:sha(p) for p in ['outputs/e3n-smoke-01.jsonl','outputs/e3n-smoke-01.traces.jsonl','outputs/e3n-smoke-01.run.json']}}
atomic_write(report_path, report)
append_experiment('research/lifemate/experiments.jsonl', {'id': 'E3n-smoke-01', 'at': now(), 'partition': 'dev-A', 'commit': meta['commit'], 'decision': 'crash-smoke-pass', 'reason': '10/10 completed without execution/backend errors; crash-only smoke, no quality evaluation. Proceed with full152 on same source/config.', 'report': report_path, 'samples': 10, 'timeouts': report['timeouts'], 'execution_errors': 0, 'backend_errors': 0, 'heldout_uses': 0, 'provenance': report['provenance']})
def update(old):
    assert old['p2_v3']['new_iterations'] == 2 and old['p2_v3']['consecutive_discards'] == 2
    old['p2_v3']['new_iterations'] = 3
    old['pending_experiment'] = {'id': 'E3n-dev-A-gold-01', 'status': 'reserved-before-launch', 'factor': 'recheck_empty_done only', 'control': 'C1', 'plan': 'research/lifemate/e3n-experiment-plan.json', 'smoke': report_path, 'reserved_at': now(), 'p2_iteration': 3}
    for job in old['queue']:
        if job['id'] == 'E3n-smoke-01':
            job.update(status='complete', report=report_path)
        if job['id'] == 'E3n-dev-A-gold-01':
            job.update(status='ready', plan='research/lifemate/e3n-experiment-plan.json', smoke=report_path)
    old['completed_steps'].append('T003-E3n-crash-smoke-01')
    old['t003_verification'].update(status='smoke-passed-full-ready', smoke_samples=10, smoke=report_path, tests=219, ruff='PASS')
    old['next_step'] = 'T003: launch full E3n152 detached with --resume; iteration3/10 reserved; evaluate/bootstrap1000/v3 gate only after completion.'
    return old
update_state('outputs/autopilot-state.json', update)
handoff = Path('research/lifemate/HANDOFF.md')
text = handoff.read_text()
start = text.index('## Job đang chạy\n')
end = text.index('## Bước vừa xong\n')
text = text[:start] + '## Job đang chạy\nE3n smoke10 complete,crash-only PASS;full152 ready,P2 iteration3/10 reserved before launch.\nNo running model;next full command in e3n-experiment-plan.json and state.queue;source frozen.\nE2n complete/discarded,never rerun;C1 remains best;dev-B1/6,validation0/2,discards2.\n' + text[end:]
text = text.replace(text.splitlines()[0], '# HANDOFF — cập nhật ' + now() + ', RUNNING',1)
text = text.replace('## Bước vừa xong\n', '## Bước vừa xong\nT003 E3n smoke10 crash PASS;no quality claim;219 unittest/no skips,Ruff lint+format PASS.\nPlan e3n-experiment-plan.json;smoke e3n-smoke-01.json;source snapshot outputs/e3n-source-01/lifemate.\nOnly --recheck-empty-done vs C1;E9/E10/ask-continues/compact flags OFF;no source edits.\n',1)
text = text.replace('P2 mới2/10', 'P2 mới3/10 (E3n reserved)')
text = text.replace('v3 mới2/10 (L1/E2n complete)', 'v3 mới3/10 (L1/E2n complete,E3n reserved)')
text = text.replace('T003:E3n recheck-empty-done trên C1;smoke10+freeze provenance trước full152,không launch trong T002.', 'T003:E3n smoke10 PASS;full152 ready;after full evaluate/bootstrap1000/v3 gate;third discard freezes P2.')
assert len(text.splitlines()) <= 150
atomic_bytes(handoff,text.encode())
print(json.dumps(report))
