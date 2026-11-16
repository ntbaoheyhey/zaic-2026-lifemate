"""Read exact historical notebook version1 through the official Kaggle API."""
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root/'outputs/handoff/v22/A/g1/operations-source-v1'), str(root/'scripts'), str(root/'src')]
from v25_collect import authenticate
from lifemate.run_io import atomic_json

job = 'v22a-f5-seg02-r02'
dest = root/'work/v27/f5-original-notebook-v1'
assert not dest.exists(), 'Preserve source retrieval evidence'
claims = json.loads((root/'outputs/handoff/kaggle-claims.json').read_text())['claims']
claim = next(c for c in claims if c['job'] == job)
assert claim['account'] == 'acc11' and claim['notebook_version'] == 1
ready = json.loads((root/'outputs/kaggle'/job/'launch/kernel-ready.json').read_text())
api = authenticate(root, 'acc11')
dest.mkdir()
api.kernels_pull(claim['kernel_slug']+'/1', str(dest/'notebook.ipynb'), metadata=True, quiet=True)
actual = hashlib.sha256((dest/'notebook.ipynb').read_bytes()).hexdigest()
receipt = {'time': datetime.now().astimezone().isoformat(), 'job': job, 'notebook_version': 1,
           'expected_sha256': ready['notebook_sha256'], 'actual_sha256': actual,
           'exact_bytes_match': actual == ready['notebook_sha256']}
atomic_json(dest/'receipt.json', receipt)
print(json.dumps(receipt), flush=True)
