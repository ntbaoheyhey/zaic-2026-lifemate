"""Verify the resumed qualified payload and publish its build context atomically."""
import datetime
import json
import os
import shutil
import sys
from pathlib import Path

sys.path[:0] = ['.worktrees/ship/scripts', '.worktrees/ship/src']
from lifemate.run_io import atomic_json
from v20_g1_evaluate import sha, verify_files

root = Path('outputs/release/v22-solution1')
load = lambda p: json.loads(Path(p).read_text())
assert not (root/'download-receipt.json').exists()
assert not (root/'context').exists()
ranges = load(root/'range-download-receipt.json')
assert ranges['status'] == 'PASS' and ranges['whole_file_sha256_verified']
job = 'v22b-release-cuda20-s1-01'
assert ranges['source_job'] == job
context = root/'download/release'
release = load(context/'release.json')
parity = load(Path('outputs/kaggle')/job/'collected/parity.json')
selection = load('outputs/handoff/v22/A2B.json')['solution1_llm']
assert release['status'] == 'qualification' and parity['status'] == 'PASS'
assert sha(context/'release.json') == parity['release_sha256']
assert release['checkpoint_spec_sha256'] == selection['spec_sha256']
assert selection['packaging_allowed_now'] and selection['checkpoint'] == 'C2-c1178'
verify_files(context, release['source_sha256'])
for component in ('llm', 'asr'):
    verify_files(context/'package/models'/component, release['models'][component]['files_sha256'])
assert not list(context.rglob('*.kaggle-partial'))
assert not list(context.rglob('*.assembled'))
assert shutil.disk_usage(root).free/2**30 >= 95
os.rename(context, root/'context')
result = {
    'time': datetime.datetime.now().astimezone().isoformat(),
    'job': job, 'notebook_version': 1, 'status': 'VERIFIED',
    'release_sha256': parity['release_sha256'],
    'whole_file_sha256_verified': True,
    'source_reused_from_qualified_assets': True,
    'range_download_receipt': 'range-download-receipt.json',
    'weights_bytes': sum(p.stat().st_size for p in (root/'context/package/models').rglob('*') if p.is_file()),
    'free_after_gib': shutil.disk_usage(root).free/2**30,
}
atomic_json(root/'download-receipt.json', result)
print(json.dumps(result), flush=True)
