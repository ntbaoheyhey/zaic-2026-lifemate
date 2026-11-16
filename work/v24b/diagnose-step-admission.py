"""Invented-clock causal diagnostic; never alters frozen inference or qualification."""

import ast
import json
import sys
import types
from pathlib import Path
from unittest.mock import patch

ROOT = Path('outputs/release/v24-solution1')
FROZEN = ROOT / 'context/package'
sys.path.insert(0, str(FROZEN / 'src'))
sys.path.append('tests')
from lifemate import native_agent
from test_baseline import CATALOG, FakeEnv, item
from test_native_agent import NativeBackend, xml
from kaggle_common import atomic_json, now, sha


def without_admission(source):
    """Remove one estimate in an in-memory counterfactual, not the on-disk source."""
    tree = ast.parse(source)
    removed = []
    class RemoveEstimate(ast.NodeTransformer):
        def visit_If(self, node):
            expr = ast.unparse(node.test)
            if expr == 'soft_deadline is not None and previous_step_started is not None':
                removed.append(node.lineno)
                return None
            return self.generic_visit(node)
    tree = RemoveEstimate().visit(tree)
    assert len(removed) == 1
    ast.fix_missing_locations(tree)
    module = types.ModuleType('lifemate.diagnostic_native_agent')
    module.__package__ = 'lifemate'
    exec(compile(tree, '<invented-clock-counterfactual>', 'exec'), module.__dict__)
    return module.run_agent, removed


def measure(run, durations):
    clock = [0.0]
    events = []
    class Backend(NativeBackend):
        def complete(self, *args, **kwargs):
            duration = durations[len(events)]
            events.append({'started': clock[0], 'planned_duration': duration,
                           'deadline': kwargs['deadline']})
            if clock[0] + duration >= kwargs['deadline']:
                clock[0] = kwargs['deadline']
                raise TimeoutError('Invented backend enforces the supplied deadline')
            clock[0] += duration
            return super().complete(*args, **kwargs)
    env = FakeEnv()
    backend = Backend([xml('light.list'), xml('light.set', id='l1', power='on'), 'Done'])
    with patch('time.monotonic', side_effect=lambda: clock[0]):
        prediction, trace = run(item(), CATALOG, env, backend, timeout=30,
                                soft_deadline=27, min_generation_seconds=3)
    return {'calls': prediction['tool_calls'], 'state_hash': prediction['state_hash'],
            'elapsed_scripted_seconds': clock[0], 'stop_reason': trace['stop_reason'],
            'events': events, 'trace': trace['trace']}


def main():
    path = FROZEN / 'src/lifemate/native_agent.py'
    assert Path(native_agent.__file__).resolve() == path.resolve()
    before = sha(path)
    source = path.read_text()
    counterfactual, removed = without_admission(source)
    cases = {}
    for name, durations in [('short_next_step_fits', [14, 2, 1]),
                            ('long_next_step_reaches_deadline', [14, 20, 1])]:
        cases[name] = {'durations': durations, 'frozen': measure(native_agent.run_agent, durations),
                       'counterfactual': measure(counterfactual, durations)}
    a, b = cases['short_next_step_fits']['frozen'], cases['short_next_step_fits']['counterfactual']
    assert len(a['calls']) == 1 and len(b['calls']) == 2 and b['elapsed_scripted_seconds'] == 17
    a, b = cases['long_next_step_reaches_deadline']['frozen'], cases['long_next_step_reaches_deadline']['counterfactual']
    assert a['calls'] == b['calls'] and b['elapsed_scripted_seconds'] == 27
    assert sha(path) == before
    report = {'time': now().isoformat(), 'status': 'CAUSAL_CPU_DIAGNOSIS',
              'source_sha256': before, 'source_commit': json.loads((ROOT/'context/release.json').read_text())['source_commit'],
              'removed_line_in_memory_only': removed, 'cases': cases,
              'finding': 'The previous-step-duration estimate can discard a shorter feasible next action. The backend deadline still terminates an overlong next step in this invented fixture.',
              'scope': 'Scripted CPU clock and invented tools only. Not public data, GPU timing, production source change, hard-watchdog qualification or tar GO.',
              'source_changed': False, 'seal_allowed': False}
    output = ROOT / 'parity-evidence/step-admission-invented-diagnosis.json'
    assert not output.exists(), 'Preserve prior diagnostic receipt'
    atomic_json(output, report)
    print(json.dumps({'path': str(output), 'sha256': sha(output), 'finding': report['finding']}))


if __name__ == '__main__':
    main()
