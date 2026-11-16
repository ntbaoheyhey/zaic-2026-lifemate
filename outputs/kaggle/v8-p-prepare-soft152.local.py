import copy
import hashlib
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, 'scripts')
from autopilot_state import atomic_write, now, update_state
from kaggle_preflight import preflight

previous = Path('outputs/kaggle/v8-p-soft24-s20-01')
ident = 'v8-p-soft24-a152-01'
target = previous.parent / ident
target.mkdir(exist_ok=False)
(target / 'kernel').mkdir()
record = json.loads((previous / 'run.json').read_text())
assert record['status'] == 'SUBMITTED'
assert record['notebook_sha256'] == hashlib.sha256((previous / 'kernel/notebook.ipynb').read_bytes()).hexdigest()
notebook = json.loads((previous / 'kernel/notebook.ipynb').read_text())
source = ''.join(notebook['cells'][0]['source'])
assert source.count('SAMPLES = 20') == 1
source = source.replace('SAMPLES = 20', 'SAMPLES = 152').replace(previous.name, ident)
notebook['cells'][0]['source'] = source.splitlines(keepends=True)
atomic_write(target / 'kernel/notebook.ipynb', notebook)
metadata = json.loads((previous / 'kernel/kernel-metadata.json').read_text())
metadata['id'] = metadata['id'].split('/')[0] + '/notebook-zaic26-' + ident
metadata['title'] = '[Notebook]ZAIC26_' + ident
assert metadata['is_private'] is True
atomic_write(target / 'kernel/kernel-metadata.json', metadata)
shutil.copy2(previous / 'expected-package.json', target / 'expected-package.json')
audit = preflight(
    target / 'kernel/notebook.ipynb',
    previous / 'dataset',
    [Path('outputs/kaggle/v7-b-asr2-epoch-01/results')],
)
atomic_write(target / 'preflight-ready.json', audit)
assert audit['model_loaded'] is False and len(audit['layouts']) == 4
result = copy.deepcopy(record)
for key in ('account', 'submitted_at', 'submit_exit', 'notebook_version', 'expected_end', 'private_sources_verified', 'submission_commit'):
    result.pop(key, None)
result.update(
    id=ident,
    status='PREPARED-AWAITING-SMOKE',
    samples=152,
    notebook_sha256=audit['notebook_sha256'],
    parent_run=previous.name,
    created_at=now(),
    preflight_checked_at=now(),
    preflight_layouts=4,
    gpu_budget_seconds=10800,
    gpu_hours_estimate=3.0,
    dataset_reused_from=str(previous / 'dataset'),
    backend_change={'soft_deadline_seconds': {'control': 0, 'candidate': 24}},
    conditions=[
        'Verified smoke20 operational PASS, matching runtime/source/model hashes and completed calls.',
        'Claim highest-quota idle account with private source access, estimate plus3h reserve.',
        'Reconcile remote inventory and rerun metadata preflight before exactly one private push.',
    ],
)
atomic_write(target / 'run.json', result)
def update(state):
    queue = state.setdefault('queue', [])
    assert not any(q.get('id') == ident for q in queue)
    queue.append({
        'id': ident,
        'command': 'outputs/kaggle/v8-p-push.local.py ' + ident,
        'reason': 'Full152 follow-up for the precommitted soft24 candidate; prepared only.',
        'conditions': result['conditions'],
        'status': 'awaiting-smoke20',
        'run_record': str(target / 'run.json'),
    })
    state['v8_P']['soft152_preparation'] = {'id': ident, 'preflight_layouts': 4, 'submitted': False, 'claim_created': False}
    return state
update_state('outputs/autopilot-state.json', update)
print(json.dumps({'id': ident, 'status': result['status'], 'preflight_layouts': 4, 'model_loaded': False, 'claim_created': False, 'source_and_weights_unchanged': True}), flush=True)
