import hashlib
import json
import os
from pathlib import Path

root = Path('work/v20/r2-input-diagnosis')
root.mkdir(exist_ok=False)
mapping = json.loads(Path('kaggle/accounts.local.json').read_text())
folder = Path(mapping['acc4']).expanduser()
os.environ['KAGGLE_CONFIG_DIR'] = str(folder)
os.environ['KAGGLE_API_TOKEN'] = (folder / 'access_token').read_text().strip()
from kaggle.api.kaggle_api_extended import KaggleApi

api = KaggleApi()
api.authenticate()
claims = json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims']
claim = next(c for c in claims if c['job'] == 'v193-r2-original-pilot-01')
spec = json.loads(Path('kaggle/jobs/v20-g0-r-01/plan.local.json').read_text())['r2_spec']
for label, suffix in [('latest', ''), ('version1', '/1')]:
    target = root / label
    target.mkdir()
    names, token = api.kernels_output(claim['kernel_slug'] + suffix, path=str(target), file_pattern=r'(^|/)training/(run\.json|checkpoint[^/]+/progress\.json)$', quiet=True, page_size=100)
    entries = []
    for p in target.rglob('*.json'):
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        entries.append({'file': str(p.relative_to(target)), 'sha256': digest, 'pinned_run': digest == spec['training_run_sha256'], 'pinned_progress': digest == spec['progress_sha256']})
    receipt = {'source': 'v193-r2-original-pilot-01', 'version': label, 'files': entries, 'more_pages': bool(token)}
    (root / (label + '.json')).write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt))
