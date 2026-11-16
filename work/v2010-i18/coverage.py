"""Bind a possible new tail fit to existing evidence, without replay or rendering."""
import base64
import datetime
import hashlib
import json
import random
from pathlib import Path


def load(path):
    return json.loads(Path(path).read_text())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def decode(plan, name):
    raw = base64.b64decode(plan['files'][name], validate=True)
    assert hashlib.sha256(raw).hexdigest() == plan['pins'][name]
    return raw


output = Path('work/v2010-i18/coverage.json')
assert not output.exists(), 'Retain the existing CPU verdict'
parent_path = Path('kaggle/jobs/v20-g1-b-02/plan.local.json')
pilot_path = Path('kaggle/jobs/v20-i13-lr-b-01/plan.local.json')
parent, pilot = load(parent_path), load(pilot_path)
pcfg = json.loads(decode(pilot, 'bundle/config.json'))
cfg = json.loads(decode(parent, 'bundle/config.json'))
assert sha(parent_path) == pcfg['baseline_plan_sha256']
rows = [json.loads(line) for line in decode(parent, 'bundle/messages.jsonl').splitlines()]
indexed = {r['id']: r for r in rows}
assert len(rows) == len(indexed) == 3267
assert list(indexed) == cfg['source_ids'] == pcfg['parent_source_ids']
order = list(indexed)
random.Random(2026).shuffle(order)
assert order[:1600] == pcfg['source_ids']
pilot_rows = [json.loads(line) for line in decode(pilot, 'bundle/messages.jsonl').splitlines()]
assert pilot_rows == [indexed[sid] for sid in order[:1600]]
collected = Path('outputs/kaggle/v20-i13-lr-b-01/collected')
training = load(collected / 'fit/training.json')
receipt = load(collected / 'collection.json')
for name in ('fit/training.json', 'fit/steps.jsonl', 'input-provenance.json'):
    assert sha(collected / name) == receipt['files_sha256'][name]
provenance = load(collected / 'input-provenance.json')
assert provenance['plan_sha256'] == sha(pilot_path)
assert provenance['file_pins'] == pilot['pins']
assert training['source_config'] == pcfg
steps = [json.loads(line) for line in (collected / 'fit/steps.jsonl').read_text().splitlines()]
seen = [r['source'] for r in steps]
assert seen == order[:1546] and training['attempts'] == 1546
assert all(r['epoch'] == 1 and r['attempt'] == n for n, r in enumerate(steps, 1))
remainder = order[len(seen):]
assert len(remainder) == 1721 and not set(seen) & set(remainder)
assert set(seen) | set(remainder) == set(indexed)
excluded = set(cfg['excluded_ancestry'])
assert excluded == set(pcfg['excluded_ancestry'])
assert not any(r['id'] in excluded or r.get('parent_id') in excluded for r in rows)
i15 = load('kaggle/jobs/v20-i15-heldout-01/plan.local.json')
spec = json.loads(decode(i15, 'spec.json'))
assert spec['adapter_sha256'] == training['adapter_sha256']
assert spec['checkpoint_record_sha256'] == sha(collected / 'fit/training.json')
assert spec['checkpoint_complete'] is False
verdict_path = Path('outputs/handoff/v20/i13-lr-b-01-verdict/report.json')
verdict = load(verdict_path)
assert verdict['status'] == 'INCOMPLETE' and verdict['training_sources'] == 1546
assert verdict['g1_pass'] is False and verdict['g3_recipe_eligible'] is False
baseline = load('outputs/handoff/v20/i13-lr-b-01-verdict/h50.json')
guard_plan = load('kaggle/jobs/v20-s1-seg01-r02/plan.local.json')
guard_cfg = json.loads(decode(guard_plan, 'bundle/evaluation/config.json'))
ids = guard_cfg['panels']['h20']
details = {r['id']: r for r in baseline['details']}
assert len(ids) == 20 and set(ids) <= set(details)
metrics = {
    'samples': 20,
    'score': 100 * sum(details[sid]['score'] for sid in ids) / 20,
    'timeouts': sum(details[sid]['timed_out'] for sid in ids),
    'execution_errors': sum(details[sid]['execution_error'] for sid in ids),
    'scope': 'descriptive subset of already scored H50; no new inference or scoring',
}
data = b''.join(json.dumps(indexed[sid], ensure_ascii=False).encode() + b'\n' for sid in remainder)
dest = Path('work/v2010-i18/remaining-messages.jsonl')
assert not dest.exists()
dest.write_bytes(data)
result = {
    'time': datetime.datetime.now().astimezone().isoformat(),
    'status': 'PASS_CPU_COVERAGE',
    'parent_job': pilot['job'],
    'parent_status': verdict['status'],
    'parent_sources': len(seen),
    'remaining_sources': len(remainder),
    'total_sources': len(indexed),
    'heldout_ancestry_overlap': 0,
    'repeated_sources': 0,
    'parent_steps_sha256': sha(collected / 'fit/steps.jsonl'),
    'parent_training_sha256': sha(collected / 'fit/training.json'),
    'parent_plan_sha256': sha(pilot_path),
    'full_plan_sha256': sha(parent_path),
    'parent_verdict_sha256': sha(verdict_path),
    'adapter_sha256': training['adapter_sha256'],
    'remaining_messages_sha256': hashlib.sha256(data).hexdigest(),
    'remaining_source_ids': remainder,
    'baseline_h20_reused': metrics,
    'gpu_launch_authorized': False,
    'g1_pass': False,
    'g3_recipe_eligible': False,
    'next_condition': 'S2 and S3 first guard verdicts must both be noncontinuable before GPU development',
}
output.write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps({k: result[k] for k in ('status', 'parent_sources', 'remaining_sources', 'total_sources', 'baseline_h20_reused', 'gpu_launch_authorized')}))
