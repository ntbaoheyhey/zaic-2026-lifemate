import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, 'scripts')
from autopilot_state import atomic_write, now
from kaggle_claims import edit_claims

p = Path('outputs/kaggle/v8-p-soft24-s20-01')
r = json.loads((p / 'run.json').read_text())
m = json.loads((p / 'kernel/kernel-metadata.json').read_text())
cred = Path(json.loads(Path('kaggle/accounts.local.json').read_text())['acc3']).expanduser()
env = dict(os.environ, KAGGLE_CONFIG_DIR=str(cred), KAGGLE_API_TOKEN=(cred / 'access_token').read_text().strip())
cli = str(Path('~/.kaggle-venv/bin/kaggle').expanduser())

def call(args, tag, timeout=60):
    x = subprocess.run([cli, *args], env=env, capture_output=True, text=True, timeout=timeout)
    log = p / (tag + '.local.json')
    atomic_write(log, {'at': now(), 'exit': x.returncode, 'stdout': x.stdout, 'stderr': x.stderr})
    log.chmod(0o600)
    assert x.returncode == 0, tag + ' failed: inspect private log'
    return x

assert hashlib.sha256((p / 'dataset/bundle.tar.gz').read_bytes()).hexdigest() == r['archive_sha256']
assert json.loads(Path('outputs/autopilot-state.json').read_text())['user_paused'] is False
with edit_claims(handoff='research/lifemate/HANDOFF.md') as d:
    c = next(c for c in d['claims'] if c['account'] == 'acc3' and c['job'] == r['id'] and c['status'] == 'claimed')
    assert c['session'] == 'P'
inv = call(['datasets', 'list', '--mine', '--page-size', '100', '--format', 'json'], 'dataset-inventory')
items = json.loads(inv.stdout)
assert len(items) < 100
assert not any(i['ref'] == m['dataset_sources'][0] for i in items), 'Dataset exists; reconcile instead of creating'
for i, ref in enumerate(m['kernel_sources']):
    call(['kernels', 'files', ref, '--page-size', '100', '--format', 'json'], f'source-access-{i}')
marker = p / 'dataset-create-attempted.local.json'
assert not marker.exists()
atomic_write(marker, {'at': now(), 'account': 'acc3', 'archive_sha256': r['archive_sha256']})
call(['datasets', 'create', '-p', str(p / 'dataset')], 'dataset-create', 180)
print('Private soft24 dataset created on acc3; archive hash unchanged.', flush=True)
