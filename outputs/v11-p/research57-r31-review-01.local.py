"""Read-only review of R's fixed training witness; no new training or selection."""
import hashlib
import json
from collections import Counter
from pathlib import Path
from autopilot_state import atomic_write, now

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

out = Path('outputs/v11-p/research57-r31-review-01.json')
assert not out.exists()
render_path = Path('outputs/v11-r41-mmr-render-cpu-01.json')
audit_path = Path('outputs/v11-r41-structured-action-audit-01.json')
render = json.loads(render_path.read_text())
audit = json.loads(audit_path.read_text())
verified = {}
for path, expected in audit['input_sha256'].items():
    assert sha(path) == expected, path
    verified[path] = expected
trajectories = {}
for path in ['outputs/v11-r5-main-trajectories-01/trajectories.jsonl',
             'outputs/v11-r3-expanded-curated-01/trajectories.jsonl']:
    for line in Path(path).read_text().splitlines():
        row = json.loads(line)
        assert row['id'] not in trajectories
        trajectories[row['id']] = row
selected = [row for row in render['details'] if row['both_fit']]
assert len(selected) == 13
audit_by = {row['source_id']: row for row in audit['details']}
canon = lambda value: json.dumps(value, sort_keys=True, ensure_ascii=False)
counts = Counter()
tools = {arm: Counter() for arm in ['control', 'r3']}
details = []
for row in selected:
    control = trajectories[row['control_trajectory']]
    candidate = trajectories[row['r3_trajectory']]
    assert control['source_id'] == candidate['source_id'] == row['source_id']
    assert control['item'] == candidate['item']
    assert control['replay_hash'] == candidate['replay_hash']
    a = [step['action'] for step in control['steps']]
    b = [step['action'] for step in candidate['steps']]
    assert len(a) == len(b)
    aa, bb = list(map(canon, a)), list(map(canon, b))
    same_sequence = aa == bb
    same_multiset = Counter(aa) == Counter(bb)
    reported = audit_by[row['source_id']]
    assert same_sequence == reported['same_action_sequence']
    assert same_multiset == reported['same_action_multiset']
    category = 'identical' if same_sequence else 'reorder_only' if same_multiset else 'changed_action_multiset'
    counts[category] += 1
    removed = list((Counter(aa) - Counter(bb)).elements())
    added = list((Counter(bb) - Counter(aa)).elements())
    names_a = Counter(x['name'] for x in a)
    names_b = Counter(x['name'] for x in b)
    tools['control'].update(names_a)
    tools['r3'].update(names_b)
    counts['changed_tool_multiset'] += names_a != names_b
    changes = []
    if names_a == names_b and len(removed) == len(added) == 1:
        old, new = json.loads(removed[0]), json.loads(added[0])
        if old['name'] == new['name']:
            for key in sorted(set(old['arguments']) | set(new['arguments'])):
                if old['arguments'].get(key) != new['arguments'].get(key):
                    changes.append({'tool': old['name'], 'field': key,
                                    'old_type': type(old['arguments'].get(key)).__name__,
                                    'new_type': type(new['arguments'].get(key)).__name__})
    details.append({'source_id': row['source_id'], 'category': category,
                    'same_item': True, 'same_recorded_replay_hash': True,
                    'removed_calls': len(removed), 'added_calls': len(added),
                    'changed_tool_multiset': names_a != names_b,
                    'single_call_argument_changes': changes})
assert counts['identical'] == 1 and counts['reorder_only'] == 4
report = {'time': now(), 'plan': 'research/lifemate/v11-p-research57-plan.json',
          'plan_sha256': sha('research/lifemate/v11-p-research57-plan.json'),
          'verified_input_sha256': verified, 'script_sha256': sha(__file__),
          'sources': 13, 'counts': dict(counts),
          'tool_frequency': {k: dict(v) for k, v in tools.items()}, 'details': details,
          'frozen_renderer_summary': render['summary'],
          'model_loaded': False, 'actual_calls_executed': 0,
          'decision': 'not-ready-for-P-model-confirmation',
          'remaining': ['R-owned full common/no-call MMR dataset not prepared',
                        'R-owned fixed full-block exposure sampler not prepared',
                        'No treatment-vs-control-vs-main heldout agent gain'],
          'limitations': ['Recorded replay hashes matched; no fresh replay performed',
                          'Exact action equality is not a semantic correctness score',
                          '13 fixed train sources do not establish generalization',
                          'No R files, state, job or model modified']}
atomic_write(out, report)
print(json.dumps({k: report[k] for k in ['sources', 'counts', 'tool_frequency', 'decision']}))
