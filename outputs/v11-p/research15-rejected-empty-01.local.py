import copy
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

sys.path[:0] = ['src', 'scripts']
from autopilot_state import atomic_write, now
from lifemate.argument_repair import repair_call
from lifemate.data import load_runtime, read_jsonl, select_rows, tools_from_catalog
from lifemate.native_agent import parse_native_plan

root = Path('../../../Downloads/train+public_test')
out = Path('outputs/v11-p/research15-rejected-empty-01.json')
assert not out.exists()
rows = select_rows(root, 'train', 'outputs/dev-ab.json', 'dev-A')
rowmap = {row['id']: row for row in rows}
catalog = tools_from_catalog(root, 'train')
runtime = load_runtime(root, 'train')
rulespath = Path('research/lifemate/v8-r34-rules.json')
rules = json.loads(rulespath.read_text())

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

assert sha(rulespath) == 'f8d173bb3d0c6bd2319110be8d8c3f8ab852cd784eb43c4f21dd718087fc8343'
envs = {}
report = {'id': 'research15-rejected-empty-01', 'time': now(),
          'script_sha256': sha(__file__), 'rules_sha256': sha(rulespath),
          'arms': {}, 'no_model': True, 'calls_executed': 0,
          'limitations': ['Descriptive devA audit only; no thresholds or rules changed.',
                         'Validation success is not semantic correctness or live agent gain.',
                         'Previous research8 replay excluded rejected proposals; this audit covers them.',
                         'Scorer schema_rejections cover executed predictions; trace validation errors cover rejected proposals.']}
paths = {
    'main-e5-gold': 'outputs/v10-d/main-gold152-01.jsonl',
    'main-bm25-gold': 'outputs/v11-p/v11-p-main-bm25-gold152-01.jsonl',
    'main-e5-audio': 'outputs/v10-d/main-audio152-01.jsonl',
    'main-bm25-audio': 'outputs/v11-p/v11-p-main-bm25-audio152-02.jsonl',
}
for arm, name in paths.items():
    path = Path(name)
    preds = read_jsonl(path)
    traces = {t['id']: t for t in read_jsonl(path.with_suffix('.traces.jsonl'))}
    run = json.loads(path.with_suffix('.run.json').read_text())
    assert run['status'] == 'complete' and run['samples'] == 152
    assert len(preds) == len(traces) == len(rowmap) == 152
    assert {p['id'] for p in preds} == set(traces) == set(rowmap)
    modes, rejected_tools, cases = Counter(), Counter(), []
    for pred in preds:
        sid = pred['id']
        if pred['tool_calls'] or not rowmap[sid]['label']['tool_calls']:
            continue
        t = traces[sid]
        assert t['executed_call_count'] == 0
        events = t['trace']
        generated = {e['step']: e for e in events if 'model_output' in e}
        rejected = [e for e in events if 'validation_error' in e]
        terminal = generated[max(generated)] if generated else {}
        blank = terminal.get('model_output') == '' and terminal.get('finish_reason') == 'stop'
        if blank and rejected:
            mechanism = 'empty_eos_after_rejection'
        elif blank and len(generated) == 1:
            mechanism = 'immediate_empty_eos'
        elif blank:
            mechanism = 'other_empty_eos'
        else:
            mechanism = 'other_zero_call'
        modes[mechanism] += 1
        case = {'id': sid, 'mechanism': mechanism, 'generation_turns': len(generated),
                'stop_reason': t['stop_reason'], 'timed_out': t['timed_out'],
                'length_finish_turns': sum(e.get('finish_reason') == 'length' for e in generated.values()),
                'rejected': []}
        for event in rejected:
            record = {'step': event['step'], 'recorded_error': event['validation_error']}
            try:
                plan, _ = parse_native_plan(event['model_output'], catalog)
            except (TypeError, ValueError) as exc:
                record.update(parser_ok=False, error=str(exc), repair_reachable=False)
                case['rejected'].append(record)
                continue
            record['parser_ok'] = True
            index = event.get('proposal_index')
            if index is None:
                record.update(repair_reachable=False, reason='No selected proposal in trace')
                case['rejected'].append(record)
                continue
            action = plan[index]
            if sid not in envs:
                envs[sid] = runtime.ToolEnv('train', sid, root=root)
            env = envs[sid]
            before_state = copy.deepcopy(env.get_state())
            repaired = repair_call(action, catalog, before_state, rules, enabled=True)
            before = env.validate(action['name'], action['arguments'])
            after = env.validate(repaired['name'], repaired['arguments'])
            assert before_state == env.get_state() and env.get_tool_calls() == []
            rejected_tools[action['name']] += 1
            record.update(tool=action['name'], before=before, after=after,
                          changed=repaired != action,
                          repair_reachable=repaired != action and not before['ok'] and after['ok'])
            case['rejected'].append(record)
        cases.append(case)
    report['arms'][arm] = {
        'source': name, 'prediction_sha256': sha(path),
        'trace_sha256': sha(path.with_suffix('.traces.jsonl')),
        'run_sha256': sha(path.with_suffix('.run.json')),
        'samples': 152, 'false_empty': len(cases), 'mechanisms': dict(modes),
        'false_empty_with_rejection': sum(bool(c['rejected']) for c in cases),
        'repair_reachable_false_empty': sum(any(e['repair_reachable'] for e in c['rejected']) for c in cases),
        'length_finish_false_empty': sum(c['length_finish_turns'] > 0 for c in cases),
        'rejected_tools': dict(rejected_tools), 'cases': cases,
    }
report['ToolEnv_count'] = len(envs)
atomic_write(out, report)
print(json.dumps({arm: {k: v for k, v in r.items() if k not in {'cases', 'prediction_sha256', 'trace_sha256', 'run_sha256'}} for arm, r in report['arms'].items()}, ensure_ascii=False))
