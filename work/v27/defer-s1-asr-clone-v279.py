"""Retire the unused staged candidate while preserving every original path."""
import json
import shutil
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from storage_clone_v279 import digest, identity, metadata

repo = Path(__file__).resolve().parents[2]
out = repo / 'work/v27/s1-asr-clone-v279'
load = lambda path: json.loads(path.read_text())
plan = load(out / 'plan.json')
check = load(out / 'precheck.json')
assert check['verdict'] == 'GO' and check['separate_checker']
assert check['plan_sha256'] == digest(out / 'plan.json')
assert not (out / 'started.json').exists()
assert not (out / 'execution.json').exists()
assert not (out / 'deferred.json').exists()
assert shutil.disk_usage(repo).free / 2**30 >= 125
for row in plan['targets']:
    path = repo / row['target']
    assert identity(path) == row['identity']
    assert metadata(path) == row['metadata']
source = repo / plan['source']
assert identity(source) == plan['source_before']['identity']
assert metadata(source) == plan['source_before']['metadata']
candidate = repo / plan['candidate']
assert candidate == out / 'candidate.safetensors'
assert identity(candidate) == plan['candidate_identity']
assert digest(candidate) == plan['sha256']
candidate.unlink()
result = {
    'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
    'status': 'DEFERRED_WITHOUT_ORIGINAL_MUTATION',
    'plan_sha256': digest(out / 'plan.json'),
    'precheck_sha256': digest(out / 'precheck.json'),
    'temporary_candidate_removed': True,
    'original_paths_unchanged': [row['target'] for row in plan['targets']],
    'free_gib': shutil.disk_usage(repo).free / 2**30,
    'capacity_gain_claimed_bytes': 0,
    'reason': 'Fresh capacity now covers the immediate S3 archive/import estimate; external change is not attributed to this preparation.',
    'image_approved': False,
    'future_execution': 'Requires a new preparation and fresh separate review; this staged candidate no longer exists.',
}
with (out / 'deferred.json').open('x') as stream:
    json.dump(result, stream, indent=2)
    stream.write('\n')
print(json.dumps(result))
