"""Reconstruct the five raw W4b runs independently for producer and checker."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from common import ROOT, HERE, load, sha, write, now, job
from parity_contract import checked_plan, source_check_path
sys.path[:0] = [str(ROOT / '.worktrees/ship/scripts'), str(ROOT / '.worktrees/ship/src'), str(ROOT / 'work/v27')]
from v24_release_parity import read_rows, run_binding, p30_comparison, notebook_comparison
from v28_parity_contract import p50_v28, valid_p50
from lifemate.data import load_runtime


def decision(report, timeouts, slow):
    identity = (valid_p50(report) and report['p30']['production_evidence_pass']
        and not report['p30']['unexpected'] and not report['p30']['production_evidence_issues']
        and report['notebook']['predictions_identical'] == 317
        and report['notebook']['all_predictions_identical']
        and report['notebook']['full_shard_verified']
        and report['runtime_binding']['status'] == 'PASS'
        and report['runtime_binding']['gpu_measurement']
        and report['notebook_execution']['cells_executed'] == 4
        and report['notebook_execution']['all_cells_unchanged']
        and all(v['exit_code'] == 0 for v in report['kit_validation'].values()))
    numeric_timing = timeouts <= 1 and slow <= 70
    return bool(identity), numeric_timing


def aggregate(key, checker=False):
    source_review = load(source_check_path(key)); assert source_review['verdict'] == 'GO'
    work = HERE / 'qualification' / key; source = work / 'source'
    assert sha(source / 'release.json') == source_review['source_release_sha256']
    release = load(source / 'release.json')
    delivery = load(ROOT / 'outputs/handoff/v22/C' / ('v27C-' + job(key) + '-delivery-v281.json'))
    reference = ROOT / delivery['file']; assert sha(reference) == release['reference_public_sha256']
    registry = [r for r in load(HERE / 'parity-registry.json')['jobs'] if r['candidate'] == key]
    assert len(registry) == 5
    parts = {}; raw_pins = {}
    for row in registry:
        name = row['job']; _, _, _, plan, plan_review = checked_plan(key, name)
        out = ROOT / 'outputs/kaggle' / name / 'collected'; collection = load(out / 'collection.json')
        raw_path = ROOT / 'outputs/handoff/v22/C' / f'v27C-{name}-raw-v281.json'; review = load(raw_path)
        assert review['verdict'] == 'GO' and review['separate_checker']
        assert review['collection_sha256'] == sha(out / 'collection.json')
        assert collection['job'] == name and collection['remote_status'] == 'COMPLETE' and collection['notebook_version'] == 1
        for rel, pin in collection['files_sha256'].items():
            assert (out / rel).resolve().is_relative_to(out.resolve()) and sha(out / rel) == pin
        assert sha(out.parent / 'launch/plan.local.json') == plan_review['plan_sha256']
        assert sha(out / 'qualified-release.json') == review['qualified_release_sha256'] == sha(source / 'release.json')
        wall = load(out / 'wall-result.json')
        assert wall['exit_code'] == 0 and wall['hard_wall_seconds'] == plan['hard_wall_seconds']
        assert wall['physical_gpu_hour_cap'] == plan['physical_gpu_hour_cap']
        prediction = out / ('result/jupyter_submission.jsonl' if row['mode'] == 'notebook' else 'submission.jsonl')
        rows = read_rows(prediction, timed=True)
        run_binding(prediction.with_suffix('.run.json'), rows, sha(source / 'release.json'), seconds=row['seconds'], shard=row['shard'])
        parts[row['mode'], row['shard']] = (prediction, out, rows)
        raw_pins[name] = {'raw_checker_sha256': sha(raw_path), 'collection_sha256': sha(out / 'collection.json')}
    assert set(parts) == {('p50', 0), ('p50', 1), ('p30', 0), ('p30', 1), ('notebook', 0)}
    dest = work / ('parity-checker' if checker else 'parity-producer')
    assert not dest.exists(), 'Preserve each aggregate attempt'; dest.mkdir()
    for mode in ('p50', 'p30'):
        for suffix in ('.jsonl', '.traces.jsonl'):
            (dest / (mode + suffix)).write_bytes(b''.join(parts[mode, s][0].with_suffix(suffix).read_bytes() for s in (0, 1)))
    nb, nb_root, nb_rows = parts['notebook', 0]; cli = parts['p50', 0][0]
    data = Path(os.environ.get('LIFEMATE_DATA_ROOT', str(Path.home() / 'Downloads/train+public_test')))
    command = [sys.executable, str(ROOT / '.worktrees/ship/scripts/v24_release_parity.py'),
        '--reference', str(reference), '--p50', str(dest / 'p50.jsonl'), '--p30', str(dest / 'p30.jsonl'),
        '--p30-traces', str(dest / 'p30.traces.jsonl'), '--output', str(dest / 'parity-v24.json'),
        '--source-commit', release['source_commit'], '--notebook', str(nb), '--notebook-cli', str(cli),
        '--qualified-release', str(source / 'release.json'),
        '--p50-runs', *[str(parts['p50', n][0].with_suffix('.run.json')) for n in (0, 1)],
        '--p30-runs', *[str(parts['p30', n][0].with_suffix('.run.json')) for n in (0, 1)],
        '--notebook-run', str(nb.with_suffix('.run.json')), '--notebook-cli-run', str(cli.with_suffix('.run.json')),
        '--notebook-source', str(source / 'predict_notebook.ipynb'), '--executed-notebook', str(nb_root / 'executed-notebook.ipynb'),
        '--data-root', str(data)]
    with (dest / 'baseline-check.log').open('x') as log:
        subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=True)
    report = load(dest / 'parity-v24.json')
    p50, p30 = [read_rows(dest / (m + '.jsonl'), timed=True) for m in ('p50', 'p30')]
    traces50, traces30 = [[json.loads(s) for s in (dest / (m + '.traces.jsonl')).read_text().splitlines()] for m in ('p50', 'p30')]
    report['p50'] = p50_v28(read_rows(reference, timed=False), p50, traces50)
    report['p30'] = p30_comparison(p50, p30, traces=traces30)
    comparison = notebook_comparison(p50[:317], nb_rows, expected=317)
    assert comparison['predictions_identical'] == report['notebook']['predictions_identical']
    replayed = []; runtime = load_runtime(data, 'public_test')
    for mode, rows, indices in [('p50', p50, [d['index'] for d in report['p50']['differences'] if d['permitted']]),
                                ('p30', p30, [d['index'] for d in report['p30']['deadline_prefixes']])]:
        for index in indices:
            row = rows[index]; env = runtime.ToolEnv('public_test', row['id'], root=data)
            for call in row['tool_calls']: env.call(call['name'], call['arguments'])
            assert env.get_tool_calls() == row['tool_calls'] and env.get_state_hash() == row['state_hash']
            replayed.append({'mode': mode, 'index': index, 'state_hash_verified': True, 'actual_calls': len(row['tool_calls'])})
    timeouts = sum(bool(t.get('watchdog_fired') or t.get('timed_out')) for t in traces50)
    slow = sum(r['time'] > 27500 for r in p50)
    identity, timing = decision(report, timeouts, slow)
    report.update(format='v28-full634-parity', status='PASS' if identity else 'FAIL',
        acceptance_authority='v28 W1.2 identity; v28.1 numeric timing gate, no inherited exception',
        original_v24_report_sha256=sha(dest / 'parity-v24.json'), prefix_state_reexecution=replayed,
        timeouts_at_50s=timeouts, T4_over_27_5s=slow,
        timing_acceptance={'numeric_gate_pass': timing, 'user_approved': False, 'decision_sha256': None})
    write(dest / 'parity.json', report)
    summary = {'time': now().isoformat(), 'candidate': key, 'verdict': 'GO' if identity and timing else 'NO-GO',
        'identity_gate_pass': identity, 'timing_ship_gate_pass': timing, 'timing_ship_gate_authorized': timing,
        'timing_exception_user_approved': False, 'separate_checker': checker, 'producer_metrics_read': False,
        'source_commit': release['source_commit'], 'qualified_release_sha256': sha(source / 'release.json'),
        'source_checker_sha256': sha(source_check_path(key)), 'raw_evidence': raw_pins,
        'parity_report': str((dest / 'parity.json').relative_to(ROOT)), 'parity_sha256': sha(dest / 'parity.json'),
        'p50_identical': report['p50']['identical'], 'p50_permitted_prefixes': report['p50']['permitted_hard_timeout_prefixes'],
        'p30_unexpected': len(report['p30']['unexpected']), 'notebook_identical': comparison['predictions_identical'],
        'timeouts_at_50s': timeouts, 'T4_over_27_5s': slow, 'prefix_states_reexecuted': len(replayed),
        'public_score': None, 'image_approved': False, 'scope': 'Full raw parity only; exact score, image and C4 still required'}
    write(dest / 'summary.json', summary)
    if checker:
        write(ROOT / 'outputs/handoff/v22/C' / f'v27C-{key}-full-parity-v281.json', summary)
    print(json.dumps({k: summary[k] for k in ('candidate', 'verdict', 'identity_gate_pass', 'timing_ship_gate_pass',
        'p50_identical', 'p50_permitted_prefixes', 'p30_unexpected', 'notebook_identical', 'timeouts_at_50s', 'T4_over_27_5s')}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('candidate', choices=['s81', 's82', 's83'])
    parser.add_argument('--checker', action='store_true'); args = parser.parse_args()
    aggregate(args.candidate, args.checker)
