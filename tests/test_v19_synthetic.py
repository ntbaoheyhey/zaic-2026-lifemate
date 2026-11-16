import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from v19_synthetic import (
    APPS,
    canonical,
    decode_teacher_completion,
    invented_tasks,
    parse_reply,
    visible_messages,
)


class SyntheticPilotTests(unittest.TestCase):
    def test_teacher_boundary_accepts_one_call_but_never_a_partial(self):
        class Tokenizer:
            eos_token_id = 0

            def decode(self, ids, **kwargs):
                return "".join(chr(i) for i in ids)

        tokenizer = Tokenizer()
        call = '<tool_call>{"name":"pantry.list_items","arguments":{}}</tool_call>'
        tokens = list(map(ord, call))
        self.assertEqual(
            decode_teacher_completion(tokens, tokenizer, stop_at_call=True), call
        )
        self.assertEqual(decode_teacher_completion(tokens + [0], tokenizer), call)
        self.assertEqual(decode_teacher_completion([ord("x"), 0], tokenizer), "x")
        for malformed in (tokens[:-1], tokens * 2, [ord("x")] + tokens, []):
            with self.assertRaises(ValueError):
                decode_teacher_completion(malformed, tokenizer, stop_at_call=True)
        with self.assertRaises(ValueError):
            decode_teacher_completion(tokens, tokenizer)

    def test_protocol_rejects_truncated_parallel_and_structured_final(self):
        action = {"name": "pantry.list_items", "arguments": {}}
        reply = "<tool_call>" + canonical(action) + "</tool_call>"
        self.assertEqual(parse_reply(reply), action)
        self.assertIsNone(parse_reply("Đã xong."))
        for bad in (
            reply * 2,
            "Xong " + reply,
            reply[:-1],
            "",
            "{}",
            "<think>x",
            '<tool_call>{"name":2,"arguments":{}}</tool_call>',
        ):
            with self.assertRaises((ValueError, TypeError)):
                parse_reply(bad)

    def test_teacher_view_excludes_generated_state_and_contract(self):
        task = {
            "visible_input": {
                "request": "Xem tủ bếp",
                "history": [],
                "context": {
                    "installed_apps": {"pantry": {"tools": ["pantry.list_items"]}}
                },
            },
            "initial_state": {"secret": "hidden-fixture-marker"},
            "reference_calls": [{"name": "secret-target-marker"}],
        }
        for policy in ("original", "grounded"):
            text = canonical(visible_messages(task, policy))
            self.assertNotIn("hidden-fixture-marker", text)
            self.assertNotIn("secret-target-marker", text)
        with self.assertRaises(ValueError):
            visible_messages(task, "unregistered")
        task["visible_input"]["context"]["installed_apps"]["pantry"]["state"] = {}
        with self.assertRaisesRegex(ValueError, "State"):
            visible_messages(task)

    @unittest.skipUnless(
        os.environ.get("LIFEMATE_DATA_ROOT"), "official runtime required"
    )
    def test_all_slots_replay_and_semantic_guards_with_official_runtime(self):
        root = Path(os.environ["LIFEMATE_DATA_ROOT"]) / "public_test"
        catalog = json.loads((root / "public_test_tools_catalog.json").read_text())
        tasks = invented_tasks(catalog)
        self.assertEqual(len(tasks), 44)
        self.assertEqual({t["app"] for t in tasks}, set(APPS))
        self.assertTrue(all(sum(t["app"] == a for t in tasks) == 4 for a in APPS))
        # A separate process prevents importing public runtime into train tests.
        with tempfile.TemporaryDirectory() as temporary:
            bundle = Path(temporary) / "bundle"
            code = r"""
import copy, json, sys
from pathlib import Path
from v19_synthetic import prepare, load_runtime, solve, verify, canonical
root, bundle = map(Path, sys.argv[1:])
report = prepare(root/'public_test_tools_catalog.json', root/'zaic_tools', bundle)
assert report['oracle_execution_pass'] == 44
runtime = load_runtime(bundle/'zaic_tools')
catalog = json.loads((bundle/'catalog.json').read_text())
tasks = json.loads((bundle/'tasks.json').read_text())
class Backend:
    def __init__(self, task):
        self.replies = iter(['<tool_call>'+canonical(c)+'</tool_call>' for c in task['reference_calls']] + ['Đã xong.'])
    def complete(self, messages, tools):
        assert 'reference_calls' not in canonical(messages)
        assert 'initial_state' not in canonical(messages)
        return next(self.replies)
for task in tasks:
    for policy in ('original', 'grounded'):
        env = runtime.Session(task['id'], task['initial_state'], catalog)
        outcome = solve(task, catalog, env, Backend(task), policy)
        assert verify(task, outcome, catalog)['accepted'], (task['id'], outcome)
    broken = copy.deepcopy(outcome)
    broken['completed'] = False
    assert not verify(task, broken, catalog)['accepted']
    broken = copy.deepcopy(outcome)
    broken['state_hash'] = 'bad-effect'
    assert 'effect_mismatch' in verify(task, broken, catalog)['reasons']
task = tasks[0]
env = runtime.Session(task['id'], task['initial_state'], catalog)
outcome = solve(task, catalog, env, Backend(task))
# Valid syntax/execution is insufficient: wrong quantity must be rejected.
wrong = copy.deepcopy(task)
wrong['reference_calls'][1]['arguments']['quantity'] = 5
other = runtime.Session(task['id'], task['initial_state'], catalog)
wrong_out = solve(task, catalog, other, Backend(wrong))
assert 'intent_write_mismatch' in verify(task, wrong_out, catalog)['reasons']
# Omitting the initial read cannot pass, even if guessed IDs happen to work.
guessed = copy.deepcopy(task)
guessed['reference_calls'] = guessed['reference_calls'][1:]
other = runtime.Session(task['id'], task['initial_state'], catalog)
guessed_out = solve(task, catalog, other, Backend(guessed))
assert 'ungrounded_id' in verify(task, guessed_out, catalog)['reasons']
# The executor returns ok=True,done=False on nonexistent IDs; reject that.
bad_id = copy.deepcopy(task)
bad_id['reference_calls'][1]['arguments']['product_id'] = 'does-not-exist'
other = runtime.Session(task['id'], task['initial_state'], catalog)
bad_out = solve(task, catalog, other, Backend(bad_id))
assert not verify(task, bad_out, catalog)['accepted']
assert any(s['result'].get('done') is False for s in bad_out['observations'])
# All copied inputs are code, catalog or newly invented tasks.
assert not list(bundle.rglob('state.json'))
assert not list(bundle.rglob('*.jsonl'))
assert not list(bundle.rglob('*.wav'))
print('44 reference executions and negative intent/effect/grounding checks passed')
"""
            result = subprocess.run(
                [sys.executable, "-c", code, str(root), str(bundle)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
