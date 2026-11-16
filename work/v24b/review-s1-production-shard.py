"""Diagnose a completed P30 shard using the unchanged full-gate predicates."""

import argparse
import json
from pathlib import Path

from kaggle_common import BUS, atomic_json, load, now, sha
from v22_results import append_results
from v24_release_parity import p30_comparison, read_rows, run_binding


parser = argparse.ArgumentParser()
parser.add_argument('--p50', required=True)
parser.add_argument('--p30', required=True)
args = parser.parse_args()
parts = {}
for mode, job, seconds in [('p50', args.p50, 50), ('p30', args.p30, 30)]:
    root = Path('outputs/kaggle') / job / 'collected'
    receipt = load(root / 'collection.json')
    assert receipt['mode'] == mode and receipt['status'] == 'COMPLETE_COMPARISON_PENDING'
    for name, pin in receipt['files_sha256'].items():
        assert sha(root / name) == pin
    release = load(root / 'qualified-release.json')
    assert release['source_commit'] == receipt['source_commit']
    rows = read_rows(root / 'submission.jsonl', timed=True)
    binding = run_binding(root / 'submission.run.json', rows,
                          sha(root / 'qualified-release.json'),
                          seconds=seconds, shard=receipt['shard'])
    parts[mode] = {'rows': rows, 'root': root, 'receipt': receipt, 'binding': binding,
                   'release_sha256': sha(root / 'qualified-release.json')}

p50, p30 = parts['p50'], parts['p30']
assert p50['receipt']['shard'] == p30['receipt']['shard']
assert p50['release_sha256'] == p30['release_sha256']
traces_path = p30['root'] / 'submission.traces.jsonl'
traces = [json.loads(line) for line in traces_path.read_text().splitlines()]
report = p30_comparison(p50['rows'], p30['rows'], expected=317, traces=traces)
report.update(source_commit=p30['receipt']['source_commit'],
              shard=p30['receipt']['shard'], p50_job=args.p50, p30_job=args.p30,
              release_sha256=p30['release_sha256'],
              p50_prediction_sha256=sha(p50['root'] / 'submission.jsonl'),
              p30_prediction_sha256=sha(p30['root'] / 'submission.jsonl'),
              p30_traces_sha256=sha(traces_path),
              full634_qualified=False, kit_validation_still_required=True)
target = Path('outputs/release/v24-solution1/parity-evidence') / (args.p30 + '-review.json')
if target.exists():
    assert load(target) == report, 'Never overwrite different production evidence'
else:
    atomic_json(target, report)
    append_results(BUS / 'RESULTS.jsonl', [{'session': 'B', 'time': now().isoformat(),
        'model': 'F5-c1646 alpha1 + WPL all5036e4', 'checkpoint': 'F5-c1646',
        'metric': 's1_p30_shard_evidence', 'value': report['production_evidence_pass'],
        'job': args.p30, 'samples': 317, 'identical': report['identical'],
        'deadline_prefixes': len(report['deadline_prefixes']),
        'unexpected': len(report['unexpected']),
        'production_evidence_issues': len(report['production_evidence_issues']),
        'report': str(target), 'report_sha256': sha(target), 'full634_qualified': False}])
print(json.dumps({'job': args.p30, 'samples': 317, 'identical': report['identical'],
                  'deadline_prefixes': len(report['deadline_prefixes']),
                  'unexpected': len(report['unexpected']),
                  'production_evidence_issues': len(report['production_evidence_issues']),
                  'full634_qualified': False}), flush=True)
