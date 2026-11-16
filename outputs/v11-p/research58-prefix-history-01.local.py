"""Observe whether rejected next calls repeat source-prefix actions."""
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from autopilot_state import atomic_write, now

base = Path('outputs/v11-p')
out = base / 'research58-prefix-history-01.json'
assert not out.exists()
sha = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
plan_path = Path('research/lifemate/v11-p-research58-plan.json')
source_path = Path('outputs/v11-r5-main-trajectories-01/trajectories.jsonl')
rendered_path = Path('outputs/v11-r5-render-main-e5-01/train-ready.jsonl')
events_path = base / 'research55-nextcall-01.events.jsonl'
plan55 = json.loads(Path('research/lifemate/v11-p-research55-plan.json').read_text())
assert sha(rendered_path) == plan55['input_sha256']
report55 = json.loads((base / 'research55-nextcall-01.json').read_text())
assert sha(events_path) == report55['events_sha256']
trajectories = {r['id']: r for line in source_path.read_text().splitlines() if (r := json.loads(line))}
selected = {r['id']: r for line in rendered_path.read_text().splitlines()
            if (r := json.loads(line))['id'] in plan55['selected_ids']}
events = [json.loads(line) for line in events_path.read_text().splitlines()]

def scalars(value):
    if isinstance(value, dict):
        for item in value.values():
            yield from scalars(item)
    elif isinstance(value, list):
        for item in value:
            yield from scalars(item)
    else:
        yield (type(value).__name__, value)

def present(value, text):
    needle = re.escape(str(value))
    return bool(re.search(r'(?<![\w])' + needle + r'(?![\w])', text))

counts = {arm: Counter() for arm in ['control', 'candidate']}
details = []
for event in events:
    row = selected[event['id']]
    trajectory = trajectories[row['trajectory_id']]
    target = trajectory['steps'][row['step']]['action']
    prior = trajectory['steps'][:row['step']]
    prior_actions = [s['action'] for s in prior]
    prior_values = {scalar for s in prior for scalar in scalars(s['result'])}
    predicted = event['calls']
    repeated = [p for p in predicted if p in prior_actions]
    future_actions = [s['action'] for s in trajectory['steps'][row['step'] + 1:]]
    later_gold_action = any(p in future_actions for p in predicted)
    assert event['exact_target_call'] == (predicted == [target])
    counts[event['arm']]['repeated_prior_calls'] += len(repeated)
    counts[event['arm']]['only_missing_next_call'] += not predicted
    counts[event['arm']]['matches_later_gold_action'] += later_gold_action
    changed_fields = []
    if len(predicted) == 1 and predicted[0]['name'] == target['name']:
        p = predicted[0]['arguments']
        g = target['arguments']
        system = row['prompt'].split('<|im_end|>', 1)[0]
        for key in sorted(set(p) | set(g)):
            if p.get(key) != g.get(key):
                v, gold = p.get(key), g.get(key)
                changed_fields.append({
                    'field': key, 'predicted_value_type': type(v).__name__,
                    'predicted_in_prior_result': (type(v).__name__, v) in prior_values,
                    'predicted_in_system_text': present(v, system),
                    'gold_in_prior_result': (type(gold).__name__, gold) in prior_values,
                    'gold_in_prompt': present(gold, row['prompt'])})
    details.append({'id': row['id'], 'arm': event['arm'], 'prior_action_count': len(prior_actions),
                    'exact': event['exact_target_call'], 'missing': not predicted,
                    'repeated_prior_call_count': len(repeated),
                    'matches_later_gold_action': later_gold_action, 'changed_fields': changed_fields})
report = {'time': now(), 'plan': str(plan_path), 'plan_sha256': sha(plan_path),
          'input_sha256': {str(p): sha(p) for p in [source_path, rendered_path, events_path]},
          'script_sha256': sha(__file__), 'counts': {k: dict(v) for k, v in counts.items()},
          'details': details, 'model_loaded': False, 'actual_calls_executed': 0,
          'decision': 'No-repeat-or-later-gold-action-explanation-in-selected-failures',
          'limitations': ['Original-train E5 teacher-forced prefixes; no currentMMR heldout score',
                          'Scalar/string exposure is not evidence of copying, attention or causality',
                          'No instruction retry, policy change, R mutation or new training']}
atomic_write(out, report)
print(json.dumps({'counts': report['counts'],
                  'wrong_field_exposure': [r for r in details if r['changed_fields']]}))
