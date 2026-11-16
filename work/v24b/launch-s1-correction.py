"""Launch one preregistered source correction with live owned-account admission."""
import argparse
import json
from pathlib import Path

from kaggle_common import BUS, atomic_json, authenticate, launch, load, locked, metadata, now, sha

p = argparse.ArgumentParser()
p.add_argument('--job', required=True)
p.add_argument('--account', choices=['acc18', 'acc19', 'acc20'], required=True)
a = p.parse_args()
root = Path('outputs/release/v24-solution1-c21-013')
stage = load(root / 'source-correction.json')
assert a.job in {row['job'] for row in stage['jobs']}
job = Path('kaggle/jobs') / a.job
pre = load(job / 'cpu-preflight.json'); plan = pre['plan']
assert sha(job / 'kernel/notebook.ipynb') == pre['notebook_sha256']
assert sha(root / 'qualification-context/release.json') == plan['qualified_release_sha256']
assert plan['source_commit'] == stage['source_commit']
assert stage['models_unchanged'] and stage['original_context_unchanged']
assert not (Path('outputs/kaggle') / a.job / 'launch/push-attempt.json').exists()
if a.account == 'acc18':
    loans = load(BUS / 'A2B.json')['released_to_B']
    assert any(row.get('account') == 'acc18' and row.get('status') == 'RETURNED_TO_B' for row in loans)
with locked(BUS / 'B-NOW.md'):
    path = BUS / 'B-NOW.md'; lines = path.read_text().splitlines()
    lines[3] = 'Current action: launch corrected-source ' + a.job + '; live inventory/quota/claim lock; original jobs preserved.'
    lines[-1] = 'Updated: ' + now().isoformat(); path.write_text('\n'.join(lines) + '\n')
prereg = {'time': now().isoformat(), 'job': a.job, 'source_commit': plan['source_commit'],
          'finding': 'C21-013', 'mode': plan['mode'], 'shard': plan['shard'],
          'samples': 317, 'sample_selection': 'Complete original ordered half; no per-ID rules or favourable repeats',
          'pass': 'P50 predictions exactly equal scored reference; P30 differences only actual-call deadline prefixes with same-device P50>27s; all production trace/state gates; notebook equality on317.',
          'source_unchanged_during_run': True, 'weights_unchanged': True,
          'hard_wall_seconds': 14400, 'physical_gpu_hour_cap': 8,
          'retry_reason': 'Independent invented-fixture wrong-output C21-013, fixed generically;2132tests and Ruff PASS.',
          'original_failed_evidence_retained': True, 'training': False, 'new_data_upload': False}
atomic_json(job / 'preregistration.json', prereg)
api, owner = authenticate(a.account)
with api.build_kaggle_client() as client:
    for kind, refs in [('datasets', pre['datasets']), ('kernels', pre['kernels'])]:
        for ref in refs:
            assert metadata(client, {'kind': kind, 'ref': ref})['isPrivate']
actual = launch(a.account, a.job, api, owner, gpu=True, kernels=pre['kernels'],
                datasets=pre['datasets'], seconds=14400, attempt=1,
                note='C21-013 corrected S1 source; unchanged weights; complete317-row same-device P50/P30 or notebook qualification; strict original gate, no row selection; physical cap8h.')
with (root / 'STATE.md').open('a') as stream:
    stream.write('\nLaunched ' + a.job + ' at ' + now().isoformat() + '; original jobs preserved.\n')
print(json.dumps({'job': a.job, 'submitted': True, 'source_commit': plan['source_commit']}))
