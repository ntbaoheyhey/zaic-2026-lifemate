"""Project full-coverage G1 from collected I04 steps, never from a speed guess."""
import argparse
import datetime
import hashlib
import json
import math
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--job', required=True)
parser.add_argument('--collected', required=True, type=Path)
parser.add_argument('--output', required=True, type=Path)
args = parser.parse_args()
assert not args.output.exists()
load = lambda p: json.loads(Path(p).read_text())
training_path = args.collected / 'fit/training.json'
steps_path = args.collected / 'fit/steps.jsonl'
plan_path = Path('kaggle/jobs') / args.job / 'plan.local.json'
assert load(plan_path)['job'] == args.job
report = {'time': datetime.datetime.now().astimezone().isoformat(), 'job': args.job,
          'arm': 'G0-B', 'parallelism': 'ddp2', 'launch_authorized': False,
          'plan_sha256': hashlib.sha256(plan_path.read_bytes()).hexdigest()}
if not training_path.exists() or not steps_path.exists():
    report.update(status='INCOMPLETE', projected_train_seconds={'2': None, '3': None},
                  reason='No completed training record and measured steps; no throughput inference')
else:
    trained = load(training_path)
    steps = [json.loads(line) for line in steps_path.read_text().splitlines()]
    assert trained['parallelism'] == 'ddp2' and trained['global_batch_size'] == 2
    assert trained['source_config'].get('supervision', 'all') == 'all'
    assert not trained['source_config'].get('compact_json', False)
    data_path = Path('outputs/handoff/v20/g0-data-03/G0-B.jsonl')
    lengths = {r['id']: len(r['input_ids']) for r in map(json.loads, data_path.read_text().splitlines())}
    assert len(lengths) == 100 and len(steps) == trained['attempts']
    seen = {}
    for index, step in enumerate(steps):
        assert step['attempt'] == index + 1 and 1 <= len(step['sources']) <= 2
        assert len(set(step['sources'])) == len(step['sources'])
        assert step['tokens'] == sum(lengths[s] for s in step['sources'])
        assert math.isfinite(step['seconds']) and step['seconds'] > 0
        if index:
            assert step['seconds'] > steps[index - 1]['seconds']
        epoch_seen = seen.setdefault(step['epoch'], set())
        assert not epoch_seen.intersection(step['sources'])
        epoch_seen.update(step['sources'])
    for epoch in trained['epochs']:
        assert epoch['sources'] == len(seen.get(epoch['epoch'], set()))
    elapsed = steps[-1]['seconds'] - steps[0]['seconds'] if len(steps) > 1 else None
    tokens = sum(s['tokens'] for s in steps[1:])
    rate = tokens / elapsed if elapsed else None
    g1_path = Path('outputs/handoff/v20/g1-manifest-01/report.json')
    g1 = load(g1_path)['templates']['G0-B']
    projected = {str(n): steps[0]['seconds'] + n * g1['tokens'] / rate if rate else None
                 for n in (2, 3)}
    report.update(status='MEASURED' if rate else 'INCOMPLETE',
                  successful_updates=trained['updates'], skipped_steps=trained['skipped_steps'],
                  epoch_history=trained['epochs'], measured_tokens=tokens,
                  measured_seconds_excluding_load_and_first_step=elapsed,
                  measured_tokens_per_second_excluding_load=rate,
                  projected_train_seconds=projected,
                  epochs_fitting11h=[n for n, s in projected.items() if s and s <= 39600],
                  peak_allocated_gib=max((s['peak_allocated_gib'] for s in steps), default=None),
                  evidence={str(p): hashlib.sha256(p.read_bytes()).hexdigest()
                            for p in (training_path, steps_path, data_path, g1_path)},
                  limitations='G0 token-mixture projection, not measured G1 wall time; includes skipped-step cost but excludes epoch-save/evaluation overhead. Different pair-length imbalance and sequence lengths may change throughput. Only fixed G0 pass plus existing <=11h projection can permit G1.')
args.output.parent.mkdir(parents=True, exist_ok=True)
args.output.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({k: report.get(k) for k in ('job', 'status', 'successful_updates',
                                          'measured_tokens_per_second_excluding_load',
                                          'epochs_fitting11h')}))
