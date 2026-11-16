import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, 'scripts')
from autopilot_state import atomic_write, now, update_state
from kaggle_claims import edit_claims
from kaggle_preflight import preflight

root = Path('outputs/kaggle/v8-p-vllm-probe-02')
run = json.loads((root / 'run.json').read_text())
selection = json.loads((root / 'selected-account-ready.local.json').read_text())
account = selection['account']
assert run['status'] == 'PREPARED-NOT-PUSHED'
assert not json.loads(Path('outputs/autopilot-state.json').read_text())['user_paused']
with edit_claims(handoff='research/lifemate/HANDOFF.md') as document:
    claim = next(c for c in document['claims'] if c['job'] == run['id'] and c['status'] == 'claimed')
    assert claim['account'] == account and claim['session'] == 'P'
metadata = json.loads((root / 'kernel/kernel-metadata.json').read_text())
metadata.update(id=selection['owner'] + '/notebook-zaic26-' + run['id'], dataset_sources=[selection['owner'] + '/lifemate-' + run['id']])
atomic_write(root / 'kernel/kernel-metadata.json', metadata)
atomic_write(root / 'dataset/dataset-metadata.json', {'id': metadata['dataset_sources'][0], 'title': 'LifeMate v8 P vLLM compatibility probe', 'licenses': [{'name': 'other'}], 'description': 'Private code-only bounded engine compatibility probe; no task data, labels, predictions or weights.'})
checked = preflight(root / 'kernel/notebook.ipynb', root / 'dataset')
assert checked['notebook_sha256'] == run['notebook_sha256']
assert len(checked['layouts']) == 4 and all(x['passed'] for x in checked['layouts'])
atomic_write(root / 'preflight-ready.json', checked)
assert hashlib.sha256((root / 'dataset/engine-probe.tar.gz').read_bytes()).hexdigest() == run['archive_sha256']
run.update(account=account, private_sources_verified=True, preflight_checked_at=now(), claimed_at=selection['claimed_at'])
atomic_write(root / 'run.json', run)
def update(state):
    assert not any(j['id'] == run['id'] for j in state['kaggle_jobs'])
    state['kaggle_jobs'].append({'id': run['id'], 'session': 'P', 'account': account, 'status': 'CLAIMED', 'slug': metadata['id'].split('/')[-1], 'run_record': str(root / 'run.json'), 'source_commit': run['source_commit'], 'notebook_sha256': run['notebook_sha256'], 'samples': 0, 'quality_evaluation': False, 'platform': 'kaggle', 'gpu': 'T4x2', 'dtype': 'float16', 'gpu_hours_estimate': .25, 'gpu_hours_before': selection['quota_remaining'], 'claim_status': 'claimed', 'created_at': now()})
    state['v8_P']['engine_probe_preparation'] = {'id': run['id'], 'account': account, 'preflight_layouts': 4, 'submitted': False, 'claim_created': True}
    return state
update_state('outputs/autopilot-state.json', update)
credential = Path(json.loads(Path('kaggle/accounts.local.json').read_text())[account]).expanduser()
env = dict(os.environ, KAGGLE_CONFIG_DIR=str(credential), KAGGLE_API_TOKEN=(credential / 'access_token').read_text().strip())
cli = str(Path('~/.kaggle-venv/bin/kaggle').expanduser())
def call(args, tag, timeout=55):
    response = subprocess.run([cli, *args], env=env, capture_output=True, text=True, timeout=timeout)
    log = root / (tag + '.local.json')
    atomic_write(log, {'at': now(), 'exit': response.returncode, 'stdout': response.stdout, 'stderr': response.stderr})
    log.chmod(0o600)
    assert response.returncode == 0, tag + ' failed; inspect private log'
    return response.stdout
items = json.loads(call(['datasets', 'list', '--mine', '--page-size', '200', '--format', 'json'], 'dataset-inventory'))
assert len(items) < 200 and not any(x['ref'] == metadata['dataset_sources'][0] for x in items)
assert not (root / 'dataset-create-attempted.local.json').exists()
atomic_write(root / 'dataset-create-attempted.local.json', {'at': now(), 'account': account, 'archive_sha256': run['archive_sha256']})
call(['datasets', 'create', '-p', str(root / 'dataset')], 'dataset-create', 120)
print(json.dumps({'job': run['id'], 'account': account, 'dataset': 'created-private', 'preflight_layouts': 4, 'archive_bytes': (root / 'dataset/engine-probe.tar.gz').stat().st_size}), flush=True)
