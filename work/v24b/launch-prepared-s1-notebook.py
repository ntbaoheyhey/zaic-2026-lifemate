"""Launch the already frozen notebook without regenerating training payloads."""
import argparse
import datetime
from pathlib import Path

from kaggle_common import (
    BUS,
    atomic_json,
    authenticate,
    launch,
    load,
    locked,
    metadata,
    now,
    sha,
)
from v20_g1_evaluate import verify_files

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--account', choices=['acc18', 'acc19', 'acc20'], required=True)
p.add_argument('--launch', action='store_true')
a = p.parse_args()
root = Path('outputs/release/v24-solution1')
jobid = 'v24b-s1-notebook-p0-01'
job = Path('kaggle/jobs') / jobid
pre = load(job / 'cpu-preflight.json')
merged = load(root / 'merge-collection.json')
qualified_path = Path('outputs/kaggle') / merged['job'] / 'collected/release/release.json'
qualified = load(qualified_path)
current = load(root / 'context/release.json')
ready = load('work/v24b/source-readiness.json')
assert ready['source_commit'] == qualified['source_commit'] == pre['source_commit']
assert ready['full_suite'] == ready['ruff'] == 'PASS'
for field in ['full_suite_log', 'ruff_log']:
    assert sha(ready[field]) == ready[field + '_sha256']
assert sha(qualified_path) == merged['release_sha256'] == pre['source_release_sha256']
assert sha(job / 'kernel/notebook.ipynb') == pre['notebook_sha256']
assert pre['status'] == 'PREPARED_FROZEN_SOURCE'
assert pre['job'] == jobid and pre['new_data_upload_required'] is False
plan = pre['plan']
assert plan['mode'] == 'notebook' and plan['shard'] == 0 and plan['seconds'] == 50
assert plan['qualified_release_sha256'] == merged['release_sha256']
assert plan['hard_wall_seconds'] == pre['hard_wall_seconds'] == 14400
assert pre['kernels'] == [merged['kernel_slug']]
assert current['status'] == qualified['status'] == 'qualification'
ignored = {'source_sha256', 'training_reproduction'}
assert {k: v for k, v in current.items() if k not in ignored} == {
    k: v for k, v in qualified.items() if k not in ignored
}
def inference(d):
    return {
        k: v for k, v in d['source_sha256'].items()
        if not k.startswith('training_code/')
    }


assert inference(current) == inference(qualified)
verify_files(root / 'context', current['source_sha256'])
assert not (Path('outputs/kaggle') / jobid / 'launch/push-attempt.json').exists()
if not a.launch:
    print({'status': 'PREPARED_PAYLOAD_VERIFIED', 'job': jobid,
           'notebook_sha256': pre['notebook_sha256'], 'gpu_launched': False})
    raise SystemExit
assert now() < datetime.datetime.fromisoformat('2026-11-16T18:00:00+07:00')
if a.account == 'acc18':
    assert now() >= datetime.datetime.fromisoformat('2026-11-14T21:40:00+07:00')
with locked(BUS / 'B-NOW.md'):
    path = BUS / 'B-NOW.md'
    lines = path.read_text().splitlines()
    lines[3] = 'Current action: launch immutable S1 notebook payload after live owned-slot quota/inventory/claim checks.'
    lines[-1] = 'Updated: ' + now().isoformat()
    path.write_text('\n'.join(lines) + '\n')
api, owner = authenticate(a.account)
with api.build_kaggle_client() as client:
    for kind, refs in [('datasets', pre['datasets']), ('kernels', pre['kernels'])]:
        for ref in refs:
            assert metadata(client, {'kind': kind, 'ref': ref})['isPrivate']
actual = launch(
    a.account, jobid, api, owner, gpu=True, kernels=pre['kernels'],
    datasets=pre['datasets'], seconds=14400,
    note='v24-B B11 S1 notebook; existing frozen source and original payload; '
         '317 rows; 50-second check; one GPU/process; inference-only; no new data upload.',
)
record = {'time': now().isoformat(), 'job': jobid, 'kernel_slug': actual,
          'source_commit': pre['source_commit'],
          'notebook_sha256': pre['notebook_sha256'],
          'qualified_release_sha256': merged['release_sha256'],
          'regenerated': False}
atomic_json(root / 'notebook-launch.json', record)
with (root / 'STATE.md').open('a') as stream:
    stream.write('\nLaunched original frozen notebook payload ' + record['time'] +
                 ': ' + jobid + '; no inference/source regeneration. Collect via '
                 'work/v24b/collect-s1-phase.py after terminal.\n')
