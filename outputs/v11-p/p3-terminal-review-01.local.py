"""Record one terminal P3 result; leave BEST promotion to explicit review."""
import json
import subprocess
from pathlib import Path

from autopilot_state import append_experiment, atomic_write, locked, now, update_state
from cuda_latency import digest
from retrieval_public_gate import load_retrieval_reference, retention_v11

job = Path('outputs/kaggle/v11-p-retrieval-a152-01')
arm = 'main-mmr-quota'
record = json.loads((job / 'run.json').read_text())
monitor = json.loads((job / 'local-monitor-01.json').read_text())
assert monitor['status'] == 'terminal-review-required', 'Wait for download/scorer or inspect monitor error'
assert record['status'] in {'COMPLETE', 'ERROR', 'CANCELLED', 'CANCELED', 'CANCEL_ACKNOWLEDGED'}
assert not json.loads(Path('outputs/autopilot-state.json').read_text())['user_paused']
receipt = json.loads(Path(record['last_status_receipt']).read_text())
assert receipt['status'] == record['status'] and receipt['exit'] == 0
assert json.loads((job / 'terminal-download-01.json').read_text())['exit'] == 0
result = {'id': job.name, 'time': now(), 'remote_status': record['status'], 'best_updated': False}
if record['status'] == 'COMPLETE':
    path = job / 'score-01.json'
    scored = json.loads(path.read_text())
    assert scored['id'] == job.name and scored['platform'] == 'kaggle'
    assert scored['runtime_verified'] is True
    assert scored['job_sha256'] == digest(job / 'run.json')
    control, candidate = scored['stages']['main-e5'], scored['stages'][arm]
    pair = scored['versus_control'][arm]['paired']
    gate = retention_v11(control, candidate, pair, control['empty_full_score'], candidate['empty_full_score'])
    assert gate == scored['versus_control'][arm]['retention']
    assert control['samples'] == candidate['samples'] == pair['samples'] == 152
    if gate['passed']:
        load_retrieval_reference(job, path, arm)
    else:
        assert arm not in scored.get('public_references', {})
    result.update(decision='qualified-for-promotion-review' if gate['passed'] else 'reject-retention-gate',
                  control=control, candidate=candidate, paired=pair, retention=gate,
                  score=str(path), score_sha256=digest(path))
else:
    result.update(decision='infrastructure-failed-needs-review', score=None)

event = {**result, 'session': 'P', 'platform': 'kaggle', 'partition': 'dev-A',
         'input_mode': 'audio', 'commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
         'reason': 'Terminal E5/MMR152; frozen v11 gain>=2, no extra timeout, empty regression<=2, no execution error'}
journal = Path('research/lifemate/experiments.jsonl')
existing = [json.loads(x) for x in journal.read_text().splitlines() if json.loads(x)['id'] == job.name]
if existing:
    assert len(existing) == 1
    assert all(existing[0].get(k) == event.get(k) for k in ('decision', 'score_sha256', 'remote_status'))
else:
    append_experiment(journal, event)

handoff = Path('outputs/handoff/candidates.json')
with locked(handoff):
    state = json.loads(handoff.read_text())
    state['P_v11'].update(updated_at=now(), status=result['decision'], mmr_kaggle_review=result)
    state['P_v11']['note'] = 'Terminal P3 reviewed; BEST unchanged until promotion review. Do not change R5 prompt yet.'
    state['last_update'] = now()
    atomic_write(handoff, state)

def advance(state):
    state['next_step'] = ('Review exact MMR promotion, then gated public/Docker' if result['decision'] == 'qualified-for-promotion-review'
                          else 'Review P3 rejection/failure, preserve E5 and follow preregistered next step')
    state['p2_v5']['phase'] = 'v11-P3-terminal-review'
    state['p2_v5']['mmr_kaggle_review'] = result
    return state
update_state('outputs/autopilot-state.json', advance)
out = job / 'terminal-review-01.json'
if out.exists():
    prior = json.loads(out.read_text())
    assert all(prior.get(k) == result.get(k) for k in ('decision', 'score_sha256', 'remote_status'))
else:
    atomic_write(out, result)
print(json.dumps(result))
