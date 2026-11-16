"""Train-only observation exposure audit; no inference or sampling changes."""
import collections
import hashlib
import json
import random
import re
from pathlib import Path
from autopilot_state import atomic_write, now
from lifemate.data import tools_from_catalog
from lifemate.native_agent import parse_native_plan

planpath = Path('research/lifemate/v11-p-research60-plan.json')
plan = json.loads(planpath.read_text())
out = Path('outputs/v11-p/research60-record-exposure-01.json')
assert not out.exists()
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
for path, expected in plan['input_sha256'].items():
    assert sha(path) == expected, path
pilot = json.loads(Path('outputs/kaggle/v11-r5-cuda-pilot-01/cuda-pilot.json').read_text())
allowed, excluded = set(pilot['allowed_sources']), set(pilot['excluded_sources'])
assert not allowed & excluded
mix = json.loads(Path('outputs/v11-r5-mixed-e5-cpu-01/report.json').read_text())
arm_by_id = {}
for arm, folder in [('main', 'outputs/v11-r5-render-main-e5-01'), ('R4', 'outputs/v11-r5-render-r4-grounded-e5-02'), ('R3', 'outputs/v11-r5-render-r3-reviewed-e5-01')]:
    path = str(Path(folder) / 'train-ready.jsonl')
    assert sha(path) == mix['input_sha256'][path]
    with Path(path).open() as stream:
        for line in stream:
            row = json.loads(line)
            assert row['id'] not in arm_by_id
            arm_by_id[row['id']] = arm

def scalar(value):
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return ('number', value)
    if isinstance(value, str):
        return ('string', value)
    return None

def leaves(value, path=()):
    if isinstance(value, dict):
        for key, child in value.items():
            yield from leaves(child, path + (key,))
    elif scalar(value) is not None:
        yield path, scalar(value)

def record_lists(value, path=()):
    if isinstance(value, dict):
        for key, child in value.items():
            yield from record_lists(child, path + (key,))
    elif isinstance(value, list):
        if len(value) >= 2 and all(isinstance(child, dict) for child in value):
            yield path, value
        for index, child in enumerate(value):
            yield from record_lists(child, path + (str(index),))

catalog = tools_from_catalog(Path('../../../Downloads/train+public_test'), 'train')
boundary = 'Kết thúc các ví dụ train độc lập. Chỉ xử lý yêu cầu thật dưới đây với CURRENT CONTEXT và lịch sử của yêu cầu thật; không dùng dữ liệu trong ví dụ làm tham chiếu.'
parsed = []
with Path('outputs/v11-r5-mixed-e5-cpu-01/train-ready.jsonl').open() as stream:
    for line in stream:
        row = json.loads(line)
        assert row['source_id'] in allowed
        assert not ({row['source_id']} | set(row['demonstration_sources'])) & excluded
        assert row['completion'].strip().endswith('<|im_end|>')
        calls, _ = parse_native_plan(row['completion'].strip().removesuffix('<|im_end|>').rstrip(), catalog)
        targets = []
        omitted = 0
        for ci, call in enumerate(calls):
            for key, value in call['arguments'].items():
                identity = scalar(value)
                kind = 'id' if key == 'id' or key.endswith('_id') else 'numeric' if isinstance(value, (int, float)) and not isinstance(value, bool) else None
                if kind and identity is not None:
                    targets.append((ci, call['name'], key, kind, identity))
                elif isinstance(value, (dict, list)):
                    omitted += 1
        rec = {k: row[k] for k in ['id', 'source_id', 'trajectory_id', 'completion_tokens', 'terminal']}
        rec.update(arm=arm_by_id[row['id']], targets=len(targets), numeric_targets=sum(t[3] == 'numeric' for t in targets), id_targets=sum(t[3] == 'id' for t in targets), omitted_structured_arguments=omitted, matches=[])
        if targets:
            assert row['prompt'].count(boundary) == 1
            actual = row['prompt'].split(boundary, 1)[1]
            responses = [json.loads(s) for s in re.findall(r'<tool_response>\s*(.*?)\s*</tool_response>', actual, re.S)]
            groups = []
            for response in responses:
                for path, records in record_lists(response):
                    field_values = collections.defaultdict(set)
                    for record in records:
                        for field_path, value in leaves(record):
                            field_values[field_path].add(value)
                    groups.append((path, len(records), field_values))
            for ci, tool, key, kind, identity in targets:
                hits = []
                for path, record_count, fields in groups:
                    for field_path, values in fields.items():
                        key_matches = field_path[-1] == key or (kind == 'id' and field_path[-1] == 'id')
                        if key_matches and identity in values and len(values) >= 2:
                            hits.append({'list_path': '.'.join(path), 'leaf_path': '.'.join(field_path), 'records': record_count, 'distinct_values': len(values)})
                if hits:
                    rec['matches'].append({'call_index': ci, 'tool': tool, 'argument': key, 'kind': kind, 'visible_groups': hits})
        parsed.append(rec)
assert len(parsed) == 5935 and len(arm_by_id) == 5935
assert {r['id'] for r in parsed} == set(arm_by_id)
config = pilot['config']
assert config['seed'] == 2026 and config['accumulation'] == 4 and config['checkpoint_steps'] == [4, 8]
order = list(range(len(parsed)))
random.Random(config['seed']).shuffle(order)
prior = json.loads(Path('outputs/v11-p/research43-pilot-temporal-exposure-01.json').read_text())
assert [parsed[i]['id'] for i in order[:32]] == prior['sampled_ids']

def summary(rows):
    matched = [r for r in rows if r['matches']]
    counts = collections.Counter(m['tool'] + '.' + m['argument'] for r in matched for m in r['matches'])
    return {'pairs': len(rows), 'sources': len({r['source_id'] for r in rows}), 'numeric_targets': sum(r['numeric_targets'] for r in rows), 'id_targets': sum(r['id_targets'] for r in rows), 'omitted_structured_arguments': sum(r['omitted_structured_arguments'] for r in rows), 'visible_record_match_pairs': len(matched), 'visible_record_match_sources': len({r['source_id'] for r in matched}), 'visible_record_match_trajectories': len({r['trajectory_id'] for r in matched}), 'numeric_matches': sum(m['kind'] == 'numeric' for r in matched for m in r['matches']), 'id_matches': sum(m['kind'] == 'id' for r in matched for m in r['matches']), 'matched_target_fields': dict(counts), 'completion_tokens_in_match_pairs': sum(r['completion_tokens'] for r in matched)}

result = {'time': now(), 'plan': str(planpath), 'plan_sha256': sha(planpath), 'script_sha256': sha(__file__), 'input_sha256': plan['input_sha256'], 'all': summary(parsed), 'by_recipe_arm': {arm: summary([r for r in parsed if r['arm'] == arm]) for arm in sorted(set(arm_by_id.values()))}, 'actual_pilot_prefixes': {str(n): summary([parsed[i] for i in order[:n]]) for n in [16, 32]}, 'checks': {'allowed_and_excluded_disjoint': True, 'source_and_demo_exclusions_verified': True, 'actual32_sampler_ids_reproduced': True, 'only_real_tool_responses': True}, 'limitations': ['Visible historical value matching is an exposure proxy, not proof that an argument requires record selection or is semantically grounded.', 'Historical observations can be stale; no current/future or hidden environment was added.', 'Counts concern the frozen E5 recipe, not a new MMR-rendered dataset or coverage of all R4 variants.', 'Numeric values can coincide; same-field condition reduces but does not eliminate incidental matches.', 'Nested/list arguments and values embedded in text are excluded. Repeated variants are not independent sources.'], 'model_loaded': False, 'R_files_modified': False, 'recipe_changed': False}
for path, expected in plan['input_sha256'].items():
    assert sha(path) == expected, path
atomic_write(out.with_suffix('.details.json'), {'matched_pairs': [r for r in parsed if r['matches']], 'actual_pilot32': [parsed[i] for i in order[:32]]})
atomic_write(out, result)
print(json.dumps({k: result[k] for k in ['all', 'by_recipe_arm', 'actual_pilot_prefixes']}, ensure_ascii=False))
