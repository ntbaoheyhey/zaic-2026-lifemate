"""Diagnose one complete P50 shard without claiming the full634 gate."""
import argparse
import json
from pathlib import Path

from kaggle_common import BUS, atomic_json, load, now, sha
from v22_results import append_results
from v24_release_parity import p50_comparison, read_rows, run_binding, timing


parser = argparse.ArgumentParser()
parser.add_argument('--job', required=True)
args = parser.parse_args()
root = Path('outputs/kaggle') / args.job / 'collected'
collection = load(root / 'collection.json')
assert collection['mode'] == 'p50'
assert collection['status'] == 'COMPLETE_COMPARISON_PENDING'
for name, pin in collection['files_sha256'].items():
    assert sha(root / name) == pin
release = load(root / 'qualified-release.json')
assert release['source_commit'] == collection['source_commit']
reference = Path('../../') / load(BUS / 'A2B.json')['solution1_llm']['public_file']
assert sha(reference) == release['reference_public_sha256']
shard = collection['shard']
assert shard in (0, 1)
reference_rows = read_rows(reference, timed=False)
assert len(reference_rows) == 634
rows = read_rows(root / 'submission.jsonl', timed=True)
binding = run_binding(root / 'submission.run.json', rows,
                      sha(root / 'qualified-release.json'), seconds=50, shard=shard)
report = p50_comparison(reference_rows[shard*317:(shard+1)*317], rows, expected=317)
report.update(job=args.job, shard=shard, source_commit=release['source_commit'],
              latency=timing(rows), runtime_binding=binding,
              reference_sha256=sha(reference), prediction_sha256=sha(root / 'submission.jsonl'),
              full634_qualified=False)
target = Path('outputs/release/v24-solution1/parity-evidence') / (args.job+'-review.json')
if target.exists():
    assert load(target) == report, 'Never replace different shard evidence'
else:
    atomic_json(target, report)
    append_results(BUS / 'RESULTS.jsonl', [{'session': 'B', 'time': now().isoformat(),
        'model': 'F5-c1646 alpha1 + WPL all5036e4', 'checkpoint': 'F5-c1646',
        'metric': 's1_p50_shard_identical', 'value': report['identical'],
        'job': args.job, 'samples': 317, 'report': str(target),
        'report_sha256': sha(target), 'full634_qualified': False}])
print(json.dumps({'job': args.job, 'samples': 317, 'identical': report['identical'],
                  'differences': len(report['differences']), 'latency': report['latency'],
                  'full634_qualified': False}), flush=True)
