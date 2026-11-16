"""Run fresh exact portal commands on sealed s83, in producer or checker mode."""
import sys as _route_sys
from pathlib import Path as _RoutePath
_route_root = _RoutePath(__file__).resolve().parents[5]
_route_sys.path[:0] = [str(_route_root / p) for p in ('work/v27/v281/swap-tools/s83', 'work/v27/v281', 'work/v27', 'work/v27/checker', '.worktrees/ship/scripts', '.worktrees/ship/src')]
import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[5]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--checker', action='store_true')
args = parser.parse_args()
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
out = root / 'outputs/release/v28-s83/final-build-v279'
context = out.parent / 'context-v279'
source = load(context / 'release.json')
assert source['status'] == 'sealed'
record = load(out / 'image.json')
image = json.loads(subprocess.check_output(['docker', 'image', 'inspect', record['image_id']]))[0]
assert image['Id'] == record['image_id']
assert image['Config'].get('Entrypoint') in (None, []) and image['Config']['Cmd'] == ['bash', '/code/predict.sh']
assert (image['Os'], image['Architecture']) == ('linux', 'amd64')
tool = root / 'research/lifemate/tools/check_portal_run.py'
assert sha(tool) == source['source_sha256']['package/scripts/check_portal_run.py']
assert record['release_sha256'] == sha(context / 'release.json')
role = 'checker' if args.checker else 'producer'
checks = {}
for label, fixture in [('K5', 'k5-private-mini'), ('K5b', 'k5-private-public-mini')]:
    data = root / 'work/v27' / fixture
    report = out / (label + '-' + role + '.json')
    assert not report.exists()
    subprocess.run([sys.executable, '-I', str(tool), image['Id'], str(data),
        str(out / (label.lower() + '-' + role + '-result')),
        '--timeout', '1800', '--json', str(report)], check=True)
    result = load(report)
    assert result['verdict'] == 'PASS' and result['selected_split'] == 'private_test'
    assert result['input'] == result['lines'] == 3 and result['exit_code'] == 0
    output = Path(result['result_dir']) / 'submission.jsonl'
    rows = [json.loads(s) for s in output.read_text().splitlines()]
    metadata = load(output.with_suffix('.run.json'))
    assert metadata['release_sha256'] == sha(context / 'release.json')
    assert metadata['split'] == 'private_test' and metadata['watchdog_seconds'] == 30
    assert not metadata['qualification_only'] and not metadata['cpu_smoke']
    traces = [json.loads(s) for s in output.with_suffix('.traces.jsonl').read_text().splitlines()]
    assert len(traces) == 3 and [t['id'] for t in traces] == [r['id'] for r in rows]
    sys.path.insert(0, str(data / 'private_test'))
    from zaic_tools import ToolEnv
    for row, trace in zip(rows, traces, strict=True):
        env = ToolEnv('private_test', row['id'], root=data)
        assert row['tool_calls'] == [] and row['state_hash'] == env.get_state_hash()
        assert trace['state_hash_known'] and trace['actual_calls_complete']
        assert trace['watchdog_seconds'] == 30 and row['time'] == int(trace['elapsed_seconds'] * 1000)
        assert trace['stop_reason'] == 'model_unavailable'
    log = Path(result['container_log']).read_text()
    assert 'Release does not have the required sealed or qualification state' not in log
    events = []
    for line in log.splitlines():
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if isinstance(item, dict):
            events.append(item)
    restarts = [e['worker_restart'] for e in events if 'worker_restart' in e]
    assert len(restarts) <= 3 and all(1 <= n <= 3 for n in restarts)
    assert any('model_start_error' in e for e in events)
    if label == 'K5b':
        decoys = {json.loads(s)['id'] for s in (data / 'public_test/public_test.jsonl').read_text().splitlines()}
        assert not decoys.intersection(row['id'] for row in rows)
    checks[label] = {'verdict': 'PASS', 'report_sha256': sha(report),
        'prediction_sha256': sha(output), 'run_sha256': sha(output.with_suffix('.run.json')),
        'trace_sha256': sha(output.with_suffix('.traces.jsonl')),
        'actual_untouched_ToolEnv_hashes_verified': 3,
        'sealed_production_entrypoint_reached': True, 'worker_restarts': restarts}
record = {'time': datetime.now().astimezone().isoformat(),
    'verdict': 'GO' if args.checker else 'PRODUCED',
    'scope': 'Exact no-argument production entrypoint on sealed s83 with real train-derived ToolEnv fallbacks and split priority. CPU-only missing-CUDA startup is expected; GPU parity and archive C4 are separate.',
    'image_id': image['Id'], 'source_commit': source['source_commit'],
    'release_sha256': sha(context / 'release.json'), 'checks': checks,
    'producer_metrics_read': False, 'separate_checker': args.checker,
    'archive_approved': False, 'VK2_ready_after_both_steps': False,
    'archive_md5': None}
target = (root / 'outputs/handoff/v22/C/v27C-s83-final-output-contract-v279.json'
          if args.checker else out / 'output-contract-producer.json')
assert not target.exists()
target.write_text(json.dumps(record, indent=2) + '\n')
print(json.dumps(record))
