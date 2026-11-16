"""Verify exact runtime and score frozen R5 heldout, preserving all old outputs."""
import argparse
import json
from pathlib import Path

from diagnose_runs import paired_bootstrap
from r11_rationalize import digest
from render_fewshot_training import verify_paths
from lifemate.data import read_jsonl, tools_from_catalog, load_runtime
from lifemate.evaluate import evaluate_train
from lifemate.run_io import atomic_json, timestamp

parser = argparse.ArgumentParser()
parser.add_argument('--step', type=int, choices=[4, 8])
args = parser.parse_args()
root = Path('data')
resume_plan_path = Path('outputs/v11-r5-main-h150-resume-plan-02.json')
plan = json.loads(resume_plan_path.read_text())
verify_paths(plan['input_sha256'])
ids = json.loads(Path('outputs/v11-r5-main-h150-manifest-01.json').read_text())['partitions']['train']
assert len(ids) == 150 and len(set(ids)) == 150
control_directory = Path('outputs/v11-r5-main-h150-complete-01')

def read_part(stem):
    stem = Path(stem)
    paths = [stem.with_suffix(s) for s in ('.jsonl', '.traces.jsonl', '.run.json')]
    predictions, traces = [read_jsonl(p) for p in paths[:2]]
    metadata = json.loads(paths[2].read_text())
    assert [r['id'] for r in predictions] == [r['id'] for r in traces]
    for pred, trace in zip(predictions, traces):
        assert trace['executed_call_count'] == len(pred['tool_calls'])
        actual = [t['executed'] for t in trace['trace'] if 'executed' in t]
        assert actual == pred['tool_calls']
    return predictions, traces, metadata, paths

def comparable_config(metadata):
    excluded = {'output', 'manifest', 'r11_adapter', 'r11_control_plan_sha256'}
    return {k: v for k, v in metadata['config'].items() if k not in excluded}

def verify_metadata(left, right):
    for key in ['source_sha256', 'models', 'dataset_sha256', 'transcripts_sha256', 'mode']:
        assert left[key] == right[key], key
    assert comparable_config(left) == comparable_config(right), 'config mismatch'
    assert left['source_sha256'] == plan['source_sha256']

first = read_part('outputs/v11-r5-main-h150-e5-30s-01')
second = read_part('outputs/v11-r5-main-h150-remaining32-e5-30s-02')
verify_metadata(first[2], second[2])
assert second[2]['status'] == 'complete'
assert len(first[0]) == 118 and len(second[0]) == 32
predictions = first[0] + second[0]
traces = first[1] + second[1]
assert [r['id'] for r in predictions] == ids
raw = {r['id']: r for r in read_jsonl(root / 'train/train.jsonl')}
selected = [raw[sid] for sid in ids]
runtime = load_runtime(root, 'train')
catalog = tools_from_catalog(root, 'train')
inputs = [resume_plan_path, *first[3], *second[3], Path(__file__)]

if not args.step:
    assert not control_directory.exists()
    control_directory.mkdir()
    metrics = evaluate_train(selected, predictions, catalog, runtime, root,
                             {r['id']: r for r in traces})
    assert not metrics['missing_predictions']
    assert all(r['hash_valid'] for r in metrics['details'])
    files = []
    for name, rows in [('predictions.jsonl', predictions), ('traces.jsonl', traces)]:
        path = control_directory / name
        with path.open('x') as handle:
            for row in rows:
                handle.write(json.dumps(row, ensure_ascii=False) + '\n')
        files.append(path)
    metric_path = control_directory / 'metrics.json'
    atomic_json(metric_path, metrics)
    files.append(metric_path)
    report = {'time': timestamp(), 'samples': 150, 'status': 'complete',
              'score': metrics['score_with_recorded_timeouts'],
              'source_sha256': first[2]['source_sha256'],
              'input_sha256': {str(p): digest(p) for p in inputs},
              'files_sha256': {str(p): digest(p) for p in files},
              'scope': 'Joined verified118 original rows and32 exact-runtime resume rows; Mac gold TRAIN-heldout only; no CUDA/A30/official score claim.'}
    atomic_json(control_directory / 'report.json', report)
    print(json.dumps({k: metrics[k] for k in ['samples', 'score_with_recorded_timeouts', 'timeouts', 'execution_errors']}))
else:
    out = Path(f'outputs/v11-r5-step{args.step}-h150-comparison-01.json')
    assert not out.exists()
    control_report = json.loads((control_directory / 'report.json').read_text())
    verify_paths(control_report['input_sha256'])
    verify_paths(control_report['files_sha256'])
    control = json.loads((control_directory / 'metrics.json').read_text())
    candidate = read_part(f'outputs/v11-r5-step{args.step}-h150-e5-30s-01')
    assert candidate[2]['status'] == 'complete'
    assert [r['id'] for r in candidate[0]] == ids
    verify_metadata(first[2], candidate[2])
    identity = candidate[2]['config']['r11_adapter']
    assert identity['report']['optimizer_steps'] == args.step
    assert identity['report_sha256'] == digest(Path(identity['directory']) / 'report.json')
    assert candidate[2]['config']['r11_control_plan_sha256'] == digest('outputs/v11-r5-main-h150-launch-plan-04.json')
    metrics = evaluate_train(selected, candidate[0], catalog, runtime, root,
                             {r['id']: r for r in candidate[1]})
    assert not metrics['missing_predictions']
    assert all(r['hash_valid'] for r in metrics['details'])
    pair = paired_bootstrap(control, metrics)
    report = {'time': timestamp(), 'step': args.step, 'control_score': control['score_with_recorded_timeouts'],
              'candidate_score': metrics['score_with_recorded_timeouts'],
              'paired': pair, 'passes_gate': pair['delta_points'] > 0 and pair['ci95'][0] > 0,
              'candidate_metrics': metrics,
              'input_sha256': {str(p): digest(p) for p in [*inputs, *candidate[3], control_directory / 'report.json']},
              'scope': 'Frozen paired Mac gold train-heldout150 agent proxy; checkpoint eligibility only, requires separate Kaggle confirmation; no fulltrain, BEST or submission.'}
    atomic_json(out, report)
    print(json.dumps({k: report[k] for k in ['step', 'control_score', 'candidate_score', 'paired', 'passes_gate']}))
