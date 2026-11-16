"""Inspect the failed I04 job without loading a model or mutating its inputs."""
import ast
import base64
import hashlib
import json
import lzma
import sys
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

sys.path[:0] = ['scripts', 'src']
from v20_ddp_cuda import replica_batches

root = Path('work/v207-i04-recovery')
job = Path('kaggle/jobs/v20-i04-ddp-b-01')
collected = Path('outputs/kaggle/v20-i04-ddp-b-01/collected')
source = ''.join(json.loads((job / 'kernel/notebook.ipynb').read_text())['cells'][0]['source'])
plan = json.loads((job / 'plan.local.json').read_text())
steps = [json.loads(line) for line in (collected / 'fit/steps.jsonl').read_text().splitlines()]
rows = [json.loads(line) for line in Path('outputs/handoff/v20/g0-data-03/G0-B.jsonl').read_text().splitlines()]
tree = ast.parse(source)
expected_wait = plan['hard_wall_seconds'] - 40
waits = [node for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) and node.func.value.id == 'process' and node.func.attr == 'wait']
original_wait = next(ast.literal_eval(kw.value) for node in waits for kw in node.keywords if kw.arg == 'timeout' and isinstance(kw.value, ast.Constant) and kw.value.value > 5)
assert original_wait == 4820 and expected_wait == 8960
wait_expression = next(node for node in waits if any(kw.arg == 'timeout' and isinstance(kw.value, ast.Constant) and kw.value.value == original_wait for kw in node.keywords))
seen = []
class Process:
    def wait(self, timeout):
        seen.append(timeout)
        assert timeout == expected_wait, f'Expected {expected_wait}, received {timeout}'
        return 0

fixture = compile(ast.Expression(body=wait_expression), '<exact-I04-wait>', 'eval')
try:
    eval(fixture, {'process': Process()})
    raise AssertionError('The recorded inconsistent deadline should fail')
except AssertionError as error:
    original_failure = str(error)
    assert original_failure == 'Expected 8960, received 4820'

# Repair only the in-memory future-template expression, never the submitted artifact.
for kw in wait_expression.keywords:
    if kw.arg == 'timeout':
        kw.value = ast.Constant(value=expected_wait)
fixed_fixture = compile(ast.fix_missing_locations(ast.Expression(body=wait_expression)), '<future-I04-wait>', 'eval')
assert eval(fixed_fixture, {'process': Process()}) == 0
last = steps[-1]
batches = replica_batches(rows, last['epoch'] - 1)
completed_in_epoch = sum(row['epoch'] == last['epoch'] for row in steps)
assert last['sources'] == [rows[i]['id'] for i in batches[completed_in_epoch - 1]]
next_rows = [rows[i] for i in batches[completed_in_epoch]]
prior_by_source = {}
for row in steps:
    for sid in row['sources']:
        prior_by_source.setdefault(sid, []).append({'attempt': row['attempt'], 'epoch': row['epoch'], 'skipped': row['skipped']})
timings = json.loads(Path('work/v206-i04/terminal-diagnosis.json').read_text())
out = {
    'time': datetime.now().astimezone().isoformat(),
    'job': plan['job'],
    'exact_deadline_reproduction': {
        'declared_seconds': plan['hard_wall_seconds'],
        'expected_wait_seconds': expected_wait,
        'recorded_wait_seconds': original_wait,
        'historical_preflight_false_positive': 'Accepted any0<timeout<=9000 and the metadata label; did not require the effective deadline.',
        'recorded_expression_failure': original_failure,
        'future_in_memory_expression_pass': seen == [4820, 8960],
        'submitted_notebook_unchanged': True,
    },
    'stall_boundary': {
        'last_completed_attempt': last['attempt'],
        'last_record_seconds_since_train_start': last['seconds'],
        'next_attempt': last['attempt'] + 1,
        'next_rows': [{'rank': rank, 'source': row['id'], 'tokens': len(row['input_ids']), 'assistant_tokens': sum(t != -100 for t in row['labels']), 'prior_completed_exposures': prior_by_source[row['id']]} for rank, row in enumerate(next_rows)],
        'rank0_last_enqueued': timings['rank0_last_enqueued_collective'],
        'rank1_first_timed_out': 6641,
        'rank1_last_enqueued': timings['rank1_last_enqueued_collective'],
        'log_has_rank0_traceback': '[rank0]: Traceback' in (collected / 'training.log').read_text(),
        'causality': 'Unknown. Prior successful exposures weaken a deterministic malformed-row explanation; they do not exclude a state-dependent CUDA, backward, communication or host stall.',
    },
    'budget': {
        'original_cap_gpu_hours': 2.5,
        'spent_gpu_hours': 1.3447666666666667,
        'remaining_gpu_hours': timings['gpu_hours_remaining'],
        'remaining_seconds': timings['gpu_hours_remaining'] * 3600,
        'existing_ddp_eval_reserve_seconds': 2400,
        'existing_worker_margin_seconds': 100,
        'optimistic_training_upper_seconds_before_setup': timings['gpu_hours_remaining'] * 3600 - 2400 - 100,
        'checkpoint_recoverable': False,
    },
    'decision': 'Do not relaunch I04 on the outer-timeout repair alone. Preserve all saved evidence and the original budget. A new causal repair and feasible full-panel plan are still required; G0/G1 remain blocked.',
    'evidence_sha256': {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in [job / 'kernel/notebook.ipynb', collected / 'training.log', collected / 'fit/steps.jsonl']},
}
(root / 'diagnosis.json').write_text(json.dumps(out, indent=2) + '\n')
print(json.dumps({'exact_deadline_original': 'REJECTED', 'in_memory_repair': 'PASS', 'failed_attempt': out['stall_boundary']['next_attempt'], 'prior_successful_exposures': [len(x['prior_completed_exposures']) for x in out['stall_boundary']['next_rows']], 'remaining_training_upper_seconds_before_setup': out['budget']['optimistic_training_upper_seconds_before_setup'], 'retry_authorized_by_evidence': False}))
