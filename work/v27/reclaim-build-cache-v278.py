"""Reclaim only unused Docker build cache after the S3 staging build."""
import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
root = Path(__file__).resolve().parents[2]
out = root / 'outputs/release/v27-s3'
assert (out / 'staging-build-v278/image.json').exists()
target = out / 'cache-reclamation-v278'
assert not target.exists()
target.mkdir()
refs = ['lifemate:v27-s1b-real-code-f5c1646-wplall-e4',
        'lifemate:v24-s1-c21-013-f5c1646-wplall-e4-payloadfix',
        'lifemate:v27-s3-vk2-staging-not-for-submission',
        'lifemate:v27-b22-real-code-f4-rehearsal',
        'lifemate-runtime:v21-qwen3-2507']
def inspect(ref):
    return json.loads(subprocess.check_output(['docker', 'image', 'inspect', ref]))[0]
before = {ref: inspect(ref)['Id'] for ref in refs}
free_before = shutil.disk_usage(root).free / 2**30
(target / 'before.json').write_text(json.dumps({'time': datetime.now().astimezone().isoformat(),
    'free_gib': free_before, 'protected_image_ids': before}, indent=2) + chr(10))
with (target / 'prune.log').open('x') as log:
    subprocess.run(['docker', 'builder', 'prune', '-f', '--keep-storage', '15GB'],
                   stdout=log, stderr=subprocess.STDOUT, check=True, timeout=600)
after = {ref: inspect(ref)['Id'] for ref in refs}
assert before == after
free_after = shutil.disk_usage(root).free / 2**30
record = {'time': datetime.now().astimezone().isoformat(), 'session': 'V27',
    'status': 'UNUSED_BUILD_CACHE_RECLAIMED', 'freed_gib': free_after - free_before,
    'df_after_gib': free_after, 'items': ['unused Docker build cache, keep-storage15GB'],
    'protected_image_ids_unchanged': True, 'images_deleted': False, 'archives_deleted': False,
    'recovery': 'Rebuild cache from pinned source contexts and retained canonical weights.'}
(target / 'receipt.json').write_text(json.dumps(record, indent=2) + chr(10))
ledger = root / 'outputs/cleanup/ledger.jsonl'
ledger.parent.mkdir(exist_ok=True)
with ledger.open('a') as f:
    f.write(json.dumps(record) + chr(10))
print(json.dumps(record))
