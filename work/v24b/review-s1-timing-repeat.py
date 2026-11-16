"""Inspect the already-launched full-shard repeat without changing any gate."""

import json
import statistics
from pathlib import Path

from kaggle_common import atomic_json, load, now, sha
from v24_release_parity import notebook_comparison, read_rows, run_binding

root = Path('outputs/release/v24-solution1')
evidence = root / 'parity-evidence'
target = evidence / 'p30-shard0-independent-timing-repeat.json'
assert not target.exists(), 'Preserve the earlier diagnostic receipt'
jobs = {'p50': 'v24b-s1-p50-p0-01', 'p30': 'v24b-s1-p30-p0-01',
        'notebook': 'v24b-s1-notebook-p0-01'}
panels = {}
pins = {}
for mode, job in jobs.items():
    out = Path('outputs/kaggle') / job / 'collected'
    receipt = load(out / 'collection.json')
    assert receipt['status'] == 'COMPLETE_COMPARISON_PENDING'
    assert receipt['mode'] == mode and receipt['shard'] == 0
    for name, pin in receipt['files_sha256'].items():
        assert sha(out / name) == pin
    prediction = Path(receipt['prediction'])
    rows = read_rows(prediction, timed=True)
    run_binding(prediction.with_suffix('.run.json'), rows,
                sha(out / 'qualified-release.json'),
                seconds=30 if mode == 'p30' else 50, shard=0)
    panels[mode] = rows
    pins[mode] = {'collection': str(out / 'collection.json'),
                  'collection_sha256': sha(out / 'collection.json'),
                  'prediction_sha256': sha(prediction),
                  'qualified_release_sha256': sha(out / 'qualified-release.json')}
assert len({v['qualified_release_sha256'] for v in pins.values()}) == 1
repeat = notebook_comparison(panels['p50'], panels['notebook'], expected=317)
review = load(evidence / 'v24b-s1-p30-p0-01-review.json')
timings = []
for entry in review['unexpected']:
    index = entry['index']
    row = panels['notebook'][index]
    assert row['id'] == entry['id']
    timings.append({**entry, 'independent_repeat_seconds': row['time'] / 1000,
                    'independent_repeat_exceeds_27': row['time'] > 27000,
                    'repeat_prediction_equal': all(
                        row[k] == panels['p50'][index][k]
                        for k in ('id', 'tool_calls', 'state_hash'))})
ratios = [b['time'] / a['time'] for a, b in
          zip(panels['p50'], panels['notebook'], strict=True) if a['time']]
report = {'time': now().isoformat(), 'status': 'DIAGNOSTIC_ONLY_NOT_QUALIFICATION',
          'source_commit': review['source_commit'], 'samples': 317,
          'comparison': repeat, 'full_panel_repeat_time_ratio_median': statistics.median(ratios),
          'original_unexpected_prefixes': timings, 'inputs': pins,
          'original_gate_unchanged': True, 'seal_allowed': False,
          'selection': 'Complete pre-existing notebook shard; no favourable row or run selection',
          'next': 'Independent review of timing comparability; original P30 FAIL remains retained.'}
atomic_json(target, report)
print(json.dumps({'timing_repeat': str(target), 'samples': 317,
                  'identical': repeat['predictions_identical'],
                  'original_unexpected_prefixes': len(timings),
                  'repeat_over_27': sum(x['independent_repeat_exceeds_27'] for x in timings),
                  'gate_unchanged': True, 'seal_allowed': False}), flush=True)
