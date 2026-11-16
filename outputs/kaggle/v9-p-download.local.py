import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, 'scripts')
from autopilot_state import atomic_write, now

ident = sys.argv[1]
state = json.loads(Path('outputs/autopilot-state.json').read_text())
job = next(j for j in state['kaggle_jobs'] if j['id'] == ident)
assert job.get('session') == 'P'
assert job['status'] in {'COMPLETE', 'ERROR', 'CANCELLED', 'CANCEL_ACKNOWLEDGED'}
root = Path('outputs/kaggle') / ident
metadata = json.loads((root / 'kernel/kernel-metadata.json').read_text())
assert metadata['is_private'] is True
cred = Path(json.loads(Path('kaggle/accounts.local.json').read_text())[job['account']]).expanduser()
env = dict(os.environ, KAGGLE_CONFIG_DIR=str(cred), KAGGLE_API_TOKEN=(cred / 'access_token').read_text().strip())
cli = str(Path('~/.kaggle-venv/bin/kaggle').expanduser())
results = root / 'results'
assert not results.exists(), 'Preserve existing artifacts; reconcile before retrying download'
results.mkdir()
pattern = r'^(?:paired-main/(?:progress\.json|(?:smoke20|audio152)-main-(?:e5|fs0)\.(?:jsonl|traces\.jsonl|run\.json|summary\.json))|paired-main-requirements\.txt|package\.json|[^/]+\.log)$'
command = [cli, 'kernels', 'output', metadata['id'] + '/1', '-p', str(results), '--file-pattern', pattern, '--page-size', '200', '-q']
response = subprocess.run(command, env=env, capture_output=True, text=True, timeout=180)
log = root / 'download-light.local.json'
atomic_write(log, {'at': now(), 'exit': response.returncode, 'stdout': response.stdout, 'stderr': response.stderr})
log.chmod(0o600)
assert response.returncode == 0, 'Download failed; inspect private log, do not replace existing files'
files = sorted(str(p.relative_to(results)) for p in results.rglob('*') if p.is_file())
print(json.dumps({'job': ident, 'account': job['account'], 'status': job['status'], 'files': files}), flush=True)
