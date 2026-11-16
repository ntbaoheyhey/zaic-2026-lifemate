import copy
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from v19_synthetic import optional_clarification_reads


class ClarificationContractTests(unittest.TestCase):
    def test_only_reviewed_read_only_prefix_can_be_optional(self):
        ask = {
            "name": "sys.ask_missing_info",
            "arguments": {"tool_name": "x.write", "params": ["quantity"]},
        }
        task = {
            "reference_calls": [{"name": "x.read", "arguments": {}}, ask],
            "clarification_contract": {
                "basis": "visible_missing",
                "ask": ask["arguments"],
                "optional_read_indices": [0],
            },
        }
        self.assertEqual(optional_clarification_reads(task, {"x.read"}), {0})
        for changed in ("retrieved_ambiguity", "unreviewed"):
            bad = copy.deepcopy(task)
            bad["clarification_contract"]["basis"] = changed
            with self.assertRaises(ValueError):
                optional_clarification_reads(bad, {"x.read"})
        bad = copy.deepcopy(task)
        bad["reference_calls"][0]["name"] = "x.write"
        with self.assertRaises(ValueError):
            optional_clarification_reads(bad, {"x.read"})
        for indices in ([True], [-1], [1], [0, 0]):
            bad = copy.deepcopy(task)
            bad["clarification_contract"]["optional_read_indices"] = indices
            with self.assertRaises(ValueError):
                optional_clarification_reads(bad, {"x.read"})
        del task["clarification_contract"]
        self.assertEqual(optional_clarification_reads(task, {"x.read"}), set())

    @unittest.skipUnless(
        os.environ.get("LIFEMATE_DATA_ROOT"), "official runtime required"
    )
    def test_program_pilot_and_clarification_guards(self):
        code = r"""
import copy, json, sys
from pathlib import Path
from v19_program_tasks import build
from v19_synthetic import digest, load_runtime, verify
root, out = map(Path, sys.argv[1:])
report = build(root/'public_test_tools_catalog.json', root/'zaic_tools', out/'pilot', 'u2pilot')
assert report['execution_pass'] == 50 and len(report['apps']) == 11
assert report['clarification_basis'] == {'act':33,'visible_missing':11,'retrieved_ambiguity':6}
tasks = json.loads((out/'pilot/tasks.json').read_text())
outcomes = json.loads((out/'pilot/outcomes.json').read_text())
catalog = json.loads((out/'pilot/catalog.json').read_text())
runtime = load_runtime(root/'zaic_tools')
assert all('reference_calls' not in json.dumps(t['visible_input']) for t in tasks)
for task, outcome in zip(tasks, outcomes):
    env = runtime.Session(task['id'], copy.deepcopy(task['initial_state']), catalog)
    for recorded in outcome['observations']:
        a = recorded['action']
        assert env.call(a['name'], a['arguments']) == recorded['result']
    assert env.get_state_hash() == outcome['state_hash']
    assert verify(task, outcome, catalog)['accepted']
    if task.get('clarification_contract', {}).get('basis') == 'retrieved_ambiguity':
        bad = copy.deepcopy(outcome)
        bad['actual_calls'] = bad['actual_calls'][-1:]
        bad['observations'] = bad['observations'][-1:]
        assert 'missing_required_read' in verify(task, bad, catalog)['reasons']
    if task['app'] == 'recipes':
        for recipe in task['initial_state']['recipes']['recipes']:
            assert recipe['ingredients'][0]['name'] in recipe['name']
bad = copy.deepcopy(outcomes[0])
bad['actual_calls'][1]['arguments']['quantity'] += 1
assert 'intent_write_mismatch' in verify(tasks[0], bad, catalog)['reasons']
bad = copy.deepcopy(outcomes[3])
bad['actual_calls'] += outcomes[0]['actual_calls'][:1]
bad['observations'] += outcomes[0]['observations'][:1]
assert 'action_after_terminal_ask' in verify(tasks[3], bad, catalog)['reasons']
held = build(root/'public_test_tools_catalog.json', root/'zaic_tools', out/'held', 'u11')
assert held['execution_pass'] == 120
h = json.loads((out/'held/tasks.json').read_text())
assert all(t['purpose'] == 'heldout_never_train' for t in h)
assert not {t['id'] for t in tasks} & {t['id'] for t in h}
assert not {t['visible_input']['request'] for t in tasks} & {t['visible_input']['request'] for t in h}
assert len({t['visible_input']['request'] for t in h}) >= 100
(out/'held/freeze.json').write_text(json.dumps({'sha256':{'tasks.json':digest(out/'held/tasks.json')}}))
scaled = build(root/'public_test_tools_catalog.json', root/'zaic_tools', out/'scale', 'u2scale', heldout=out/'held', count=50)
assert scaled['execution_pass'] == 50 and scaled['cross_app_tasks'] > 0
assert scaled['scenario_hashes'] == 50
s = json.loads((out/'scale/tasks.json').read_text())
assert s[0]['reference_calls'][1]['arguments']['quantity'] == 3
assert '3 hộp' in s[0]['visible_input']['request']
assert len(s[0]['visible_input']['context']['installed_apps']) == 2
assert all(t['purpose'] != 'heldout_never_train' for t in s)
for count in (0,1901,True):
    try:
        build(root/'public_test_tools_catalog.json',root/'zaic_tools',out/'bad','u2scale',heldout=out/'held',count=count)
    except ValueError:
        pass
    else:
        raise AssertionError('Unbounded scale accepted')
(out/'held/tasks.json').write_text('[]')
try:
    build(root/'public_test_tools_catalog.json',root/'zaic_tools',out/'changed','u2scale',heldout=out/'held',count=1)
except ValueError:
    pass
else:
    raise AssertionError('Changed heldout manifest accepted')
"""
        with tempfile.TemporaryDirectory() as temp:
            result = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    code,
                    str(Path(os.environ["LIFEMATE_DATA_ROOT"]) / "public_test"),
                    temp,
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
