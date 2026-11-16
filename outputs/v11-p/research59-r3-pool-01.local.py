"""Classify wider R3 novelty without changing R's fixed witness or training data."""
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from autopilot_state import atomic_write, now

out = Path('outputs/v11-p/research59-r3-pool-01.json')
assert not out.exists()
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
match = json.loads(Path('outputs/v11-r41-source-match-cpu-01.json').read_text())
novel_path = Path('outputs/v11-r33-expanded-novelty-01.json')
assert sha(novel_path) == match['input_sha256'][str(novel_path)]
novel = json.loads(novel_path.read_text())
novel_ids = {r['id'] for r in novel['details'] if r['category'] != 'exact_prior_pair' and not r['terminal']}
assert len(novel_ids) == 116
verified = {str(novel_path): sha(novel_path)}

def read_groups(path):
    assert sha(path) == match['input_sha256'][str(path)]
    verified[str(path)] = sha(path)
    groups = defaultdict(list)
    with Path(path).open() as stream:
        for line in stream:
            r = json.loads(line)
            groups[r['trajectory_id']].append({
                'id': r['id'], 'source': r['source_id'], 'mode': r['input_mode'],
                'step': r['step'], 'terminal': r['terminal'],
                'tokens': r['completion_tokens'],
                'initial_sha': hashlib.sha256(r['prompt'].encode()).hexdigest() if r['step'] == 0 else None})
    result = {}
    for tid, rows in groups.items():
        rows.sort(key=lambda r: r['step'])
        assert [r['step'] for r in rows] == list(range(len(rows)))
        assert sum(r['terminal'] for r in rows) == 1 and rows[-1]['terminal']
        result[tid] = {'source': rows[0]['source'], 'mode': rows[0]['mode'],
                       'initial_sha': rows[0]['initial_sha'], 'pairs': len(rows),
                       'tokens': sum(r['tokens'] for r in rows),
                       'novel_ids': [r['id'] for r in rows if r['id'] in novel_ids]}
    return result

main = read_groups(Path('outputs/v11-r5-render-main-e5-01/train-ready.jsonl'))
r3 = read_groups(Path('outputs/v11-r3-expanded-render-e5-02/train-ready.jsonl'))
trajectories = {}
prior_review = json.loads(Path('outputs/v11-p/research57-r31-review-01.json').read_text())
for path in ['outputs/v11-r5-main-trajectories-01/trajectories.jsonl',
             'outputs/v11-r3-expanded-curated-01/trajectories.jsonl']:
    assert sha(path) == prior_review['verified_input_sha256'][path]
    verified[path] = sha(path)
    with Path(path).open() as stream:
        for line in stream:
            r = json.loads(line)
            assert r['id'] not in trajectories
            trajectories[r['id']] = r
main_by = defaultdict(list)
for tid, row in main.items():
    main_by[row['source'], row['mode'], row['initial_sha'], row['pairs']].append(tid)
mmr = json.loads(Path('outputs/v11-r41-mmr-render-cpu-01.json').read_text())
witness_ids = {r['r3_trajectory'] for r in match['strict_witness']}
fit_ids = {r['r3_trajectory'] for r in mmr['details'] if r['both_fit']}
canon = lambda obj: json.dumps(obj, ensure_ascii=False, sort_keys=True)
summaries = {stage: Counter() for stage in ['all90', 'equal_target_tokens17', 'witness15', 'mmr_fit13']}
field_types = {stage: Counter() for stage in summaries}
fields = Counter()
details = []
for tid, row in sorted(r3.items()):
    if not row['novel_ids']:
        continue
    matching = main_by[row['source'], row['mode'], row['initial_sha'], row['pairs']]
    assert len(matching) == 1
    base_id = matching[0]
    base_row = main[base_id]
    a, b = trajectories[base_id], trajectories[tid]
    assert a['item'] == b['item'] and a['replay_hash'] == b['replay_hash']
    ca = [s['action'] for s in a['steps']]
    cb = [s['action'] for s in b['steps']]
    aa, bb = list(map(canon, ca)), list(map(canon, cb))
    ma, mb = Counter(aa), Counter(bb)
    names_equal = Counter(x['name'] for x in ca) == Counter(x['name'] for x in cb)
    category = 'identical' if aa == bb else 'reorder_only' if ma == mb else 'changed_action_multiset'
    removed, added = list((ma-mb).elements()), list((mb-ma).elements())
    changes = []
    if names_equal and len(removed) == len(added) == 1:
        old, new = json.loads(removed[0]), json.loads(added[0])
        if old['name'] == new['name']:
            for key in sorted(set(old['arguments']) | set(new['arguments'])):
                before, after = old['arguments'].get(key), new['arguments'].get(key)
                if before == after:
                    continue
                values = [before, after]
                if key.endswith(('_id', '_ids')) or key in ['id', 'ids']:
                    kind = 'id_like_field'
                elif any(isinstance(v, (int, float)) and not isinstance(v, bool) for v in values):
                    kind = 'numeric_value'
                elif any(isinstance(v, str) and re.match(r'^\d{4}-\d{2}-\d{2}', v) for v in values):
                    kind = 'date_or_timestamp_text'
                elif all(isinstance(v, str) for v in values):
                    kind = 'other_text'
                else:
                    kind = 'other_type_or_presence'
                changes.append({'tool': old['name'], 'field': key, 'kind': kind})
                fields[old['name'] + '.' + key] += 1
    stages = ['all90']
    if row['tokens'] == base_row['tokens']:
        stages.append('equal_target_tokens17')
    if tid in witness_ids:
        stages.append('witness15')
    if tid in fit_ids:
        stages.append('mmr_fit13')
    for stage in stages:
        summaries[stage]['trajectories'] += 1
        summaries[stage][category] += 1
        summaries[stage]['changed_tool_multiset'] += not names_equal
        summaries[stage]['unclassified_multiset_change'] += category == 'changed_action_multiset' and not changes
        field_types[stage].update(x['kind'] for x in changes)
    details.append({'source_id': row['source'], 'r3_trajectory': tid, 'control_trajectory': base_id,
                    'category': category, 'same_tool_multiset': names_equal,
                    'single_call_changes': changes, 'stages': stages,
                    'same_input_and_recorded_replay_hash': True})
assert len(details) == 90 and len({r['source_id'] for r in details}) == 60
assert summaries['equal_target_tokens17']['trajectories'] == 17
assert summaries['witness15']['trajectories'] == 15 and summaries['mmr_fit13']['trajectories'] == 13
report = {'time': now(), 'plan': 'research/lifemate/v11-p-research59-plan.json',
          'plan_sha256': sha('research/lifemate/v11-p-research59-plan.json'),
          'script_sha256': sha(__file__), 'verified_input_sha256': verified,
          'summary': {k: dict(v) for k,v in summaries.items()},
          'changed_field_types': {k: dict(v) for k,v in field_types.items()},
          'all_changed_fields': dict(fields), 'details': details, 'model_loaded': False,
          'actual_calls_executed': 0, 'R_files_modified': False,
          'scope': 'The90 historical-E5 novel trajectories with original-main matched inputs; not all expandedR3 or groundedR4',
          'limitations': ['Recorded replay hash equality is not a new replay or model gain',
                          'Exact action/field taxonomy is not semantic usefulness',
                          'No changed witness, sampler, data recipe, threshold or training']}
atomic_write(out, report)
print(json.dumps({k: report[k] for k in ['summary','changed_field_types','all_changed_fields']}))
