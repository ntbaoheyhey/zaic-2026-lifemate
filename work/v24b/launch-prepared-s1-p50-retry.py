"""Relocate the unchanged P50 shard only after the prior own job is terminal."""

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

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--account', choices=['acc19', 'acc20'], default='acc19')
parser.add_argument('--launch', action='store_true')
args = parser.parse_args()
old_job = 'v24b-s1-p50-p1-01'
new_job = 'v24b-s1-p50-p1-02'
old_root = Path('kaggle/jobs') / old_job
new_root = Path('kaggle/jobs') / new_job
pre = load(new_root / 'cpu-preflight.json')
old_pre = load(old_root / 'cpu-preflight.json')
assert pre['replaces'] == old_job and pre['job'] == new_job
assert sha(new_root / 'kernel/notebook.ipynb') == pre['notebook_sha256']
assert sha(old_root / 'kernel/notebook.ipynb') == old_pre['notebook_sha256']
new_note = load(new_root / 'kernel/notebook.ipynb')
old_note = load(old_root / 'kernel/notebook.ipynb')
old_source = ''.join(old_note['cells'][0]['source'])
new_source = ''.join(new_note['cells'][0]['source'])
assert old_source.count(old_job) == new_source.count(new_job) == 1
assert new_source.replace(new_job, old_job) == old_source
assert {k: v for k, v in pre['plan'].items() if k != 'job'} == {
    k: v for k, v in old_pre['plan'].items() if k != 'job'
}
for key in ['source_commit', 'source_release_sha256', 'datasets', 'kernels']:
    assert pre[key] == old_pre[key]
assert pre['new_data_upload_required'] is False
assert pre['plan']['mode'] == 'p50' and pre['plan']['shard'] == 1
assert pre['plan']['seconds'] == 50 and pre['hard_wall_seconds'] == 14400
root = Path('outputs/release/v24-solution1')
current = load(root / 'context/release.json')
qualified_path = Path('outputs/kaggle/v24b-s1-merge-01/collected/release/release.json')
qualified = load(qualified_path)
ready = load('work/v24b/source-readiness.json')
assert current['status'] == qualified['status'] == 'qualification'
assert current['source_commit'] == ready['source_commit'] == pre['source_commit']
assert sha(qualified_path) == pre['source_release_sha256']
assert ready['full_suite'] == ready['ruff'] == 'PASS'
for field in ['full_suite_log', 'ruff_log']:
    assert sha(ready[field]) == ready[field + '_sha256']
assert {k: v for k, v in current['source_sha256'].items()
        if not k.startswith('training_code/')} == {
    k: v for k, v in qualified['source_sha256'].items()
    if not k.startswith('training_code/')
}
verify_files(root / 'context', current['source_sha256'])
assert not (Path('outputs/kaggle') / new_job / 'launch/push-attempt.json').exists()
if not args.launch:
    print({'status': 'PREPARED_PAYLOAD_VERIFIED', 'job': new_job,
           'source_equal_except_job_label': True, 'gpu_launched': False})
    raise SystemExit

assert now() < datetime.datetime.fromisoformat('2026-11-16T18:00:00+07:00')
old_claim = next(c for c in load('outputs/handoff/kaggle-claims.json')['claims']
                 if c['job'] == old_job)
assert old_claim['session'] == 'V24B' and old_claim['status'] == 'done'
terminal = load(Path('outputs/kaggle') / old_job / 'collected/terminal.json')
assert terminal['job'] == old_job and old_claim.get('collected_at')
assert terminal['remote_status'] in {'ERROR', 'CANCELLED', 'CANCEL_ACKNOWLEDGED'}
old_api, _ = authenticate(old_claim['account'])
remote = str(old_api.kernels_status(old_claim['kernel_slug']).status).split('.')[-1]
assert remote in {'ERROR', 'CANCELLED', 'CANCEL_ACKNOWLEDGED'}, 'No live duplicate'
with locked(BUS / 'B-NOW.md'):
    path = BUS / 'B-NOW.md'
    lines = path.read_text().splitlines()
    lines[3] = 'Current action: relocate frozen P50p1 after prior attempt terminal; live owned admission required.'
    lines[-1] = 'Updated: ' + now().isoformat()
    path.write_text('\n'.join(lines) + '\n')
api, owner = authenticate(args.account)
with api.build_kaggle_client() as client:
    for kind, refs in [('datasets', pre['datasets']), ('kernels', pre['kernels'])]:
        for ref in refs:
            assert metadata(client, {'kind': kind, 'ref': ref})['isPrivate']
actual = launch(
    args.account, new_job, api, owner, gpu=True, kernels=pre['kernels'],
    datasets=pre['datasets'], seconds=14400, attempt=2,
    note='Owned queued predecessor terminal and collected; unchanged frozen P50 shard1. '
         'Only job label changed; no new data; one GPU/process; physical cap8h.',
)
record = {'time': now().isoformat(), 'job': new_job, 'kernel_slug': actual,
          'replaces': old_job, 'source_commit': pre['source_commit'],
          'notebook_sha256': pre['notebook_sha256'],
          'previous_terminal_status': remote, 'payload_regenerated': False}
atomic_json(root / 'p50-shard1-relocation-launch.json', record)
with (root / 'STATE.md').open('a') as stream:
    stream.write('\nRelocated P50p1 at ' + record['time'] + ': ' + new_job +
                 '; previous attempt terminal and collected. Use this new job in '
                 'both full parity review commands.\n')
