"""Reuse complete verified pairs; require a concrete state-changing error."""

import collections
import datetime
import hashlib
import json
import sys
from pathlib import Path

repo = Path.cwd()
sys.path[:0] = [str(repo / '.worktrees/train/src')]
from lifemate.data import tools_from_catalog

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)

source = repo / 'work/v2010-i16'
output = repo / 'work/v2010-i17'
assert not output.exists(), 'Never repeat this screen or overwrite its result'
report = json.loads((source / 'report.json').read_text())
assert sha(source / 'pairs.jsonl') == report['pairs_sha256']
assert all(sha(repo / p) == h for p, h in report['input_sha256'].items())
assert json.loads((source / 'audit-verdict.json').read_text())['status'] == 'FAIL_MANUAL_PREFERENCE_QUALITY'
catalog = tools_from_catalog(Path('/Users/bao/Downloads/train+public_test'), 'train')
pairs = [json.loads(line) for line in (source / 'pairs.jsonl').read_text().splitlines()]

def writes(pair, side):
    return [
        call['function']
        for message in pair[side][pair['first_current_message']:]
        for call in message.get('tool_calls', [])
        if catalog[call['function']['name']].get('kind') == 'write'
    ]

def projection(call):
    properties = catalog[call['name']]['parameters'].get('properties', {})
    selected = {}
    for key, value in call['arguments'].items():
        schema = properties.get(key, {})
        concrete = (
            schema.get('type') in ('number', 'integer', 'boolean')
            or bool(schema.get('enum'))
            or key.endswith(('_id', '_ids'))
            or key in {'time', 'date', 'start', 'end', 'date_from', 'date_to', 'phone', 'phone_number'}
        )
        if concrete:
            selected[key] = value
    return canonical({'name': call['name'], 'arguments': selected})

accepted = []
exclusions = collections.Counter()
witnesses = collections.Counter()
for pair in pairs:
    if pair['negative_full_state_matches'] is not False:
        exclusions['same_final_state'] += 1
        continue
    chosen, rejected = writes(pair, 'chosen'), writes(pair, 'rejected')
    chosen_names = collections.Counter(call['name'] for call in chosen)
    rejected_names = collections.Counter(call['name'] for call in rejected)
    missing, extra = chosen_names - rejected_names, rejected_names - chosen_names
    before = collections.Counter(map(projection, chosen))
    after = collections.Counter(map(projection, rejected))
    if missing or extra:
        kind = 'missing_or_extra_write'
        witness = {'kind': kind, 'missing': dict(missing), 'extra': dict(extra)}
    elif before != after:
        kind = 'typed_write_argument_differs'
        witness = {'kind': kind, 'chosen_only': list((before - after).elements()), 'rejected_only': list((after - before).elements())}
    else:
        exclusions['no_concrete_write_error'] += 1
        continue
    assert pair['chosen_tokens'] <= 16384 and pair['rejected_tokens'] <= 16384
    accepted.append({**pair, 'parent_pair_id': pair['id'], 'id': pair['id'].replace('i16-', 'i17-', 1), 'error_witness': witness})
    witnesses[kind] += 1

parents = sorted({pair['parent_id'] for pair in accepted})
audit = sorted(accepted, key=lambda pair: hashlib.sha256(('v2010-i17-audit:' + pair['id']).encode()).hexdigest())[:20]
output.mkdir(parents=True)
with (output / 'pairs.jsonl').open('x') as stream:
    for pair in accepted:
        stream.write(json.dumps(pair, ensure_ascii=False) + '\n')
(output / 'audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')
summary = {
    'time': datetime.datetime.now().astimezone().isoformat(),
    'initiative': 'I17',
    'status': 'AWAIT_MANUAL_AUDIT' if len(parents) >= 30 else 'FAIL_CPU_DIVERSITY',
    'pairs': len(accepted), 'paired_parents': len(parents), 'minimum_parents': 30,
    'exclusions': dict(exclusions), 'witnesses': dict(witnesses),
    'maximum_tokens': max((max(p['chosen_tokens'], p['rejected_tokens']) for p in accepted), default=0),
    'heldout_ancestry_overlap': report['heldout_ancestry_overlap'],
    'new_rollouts': 0, 'new_environment_replays': 0, 'gpu_hours': 0,
    'i16_verdict_retained': 'FAIL_MANUAL_PREFERENCE_QUALITY',
    'inherited_pair_data_sha256': sha(source / 'pairs.jsonl'),
    'inherited_report_sha256': sha(source / 'report.json'),
    'filter_sha256': sha(Path(__file__)),
    'pairs_sha256': sha(output / 'pairs.jsonl'), 'audit_sha256': sha(output / 'audit.json'),
    'training_eligible': False, 'g3_recipe_eligible': False,
}
(output / 'report.json').write_text(json.dumps(summary, indent=2) + '\n')
print(json.dumps(summary))
