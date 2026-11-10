import copy
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from v20_dependency_tasks import followup


class DependencyTasksTests(unittest.TestCase):
    def test_contact_binding_uses_changed_observation_and_rejects_ambiguity(self):
        policy = {"family": "contact-phone", "name": "Hải Yến"}
        observation = {
            "ok": True,
            "contacts": [{"name": "Hải Yến", "phone": "0911111111"}],
        }
        first = followup(policy, observation)
        changed = copy.deepcopy(observation)
        changed["contacts"][0]["phone"] = "0922222222"
        second = followup(policy, changed)
        self.assertNotEqual(first, second)
        self.assertEqual(second["arguments"]["phone_number"], "0922222222")
        changed["contacts"] *= 2
        with self.assertRaises(ValueError):
            followup(policy, changed)

    def test_threshold_boundary_never_writes_without_permission(self):
        policy = {"family": "conditional-note", "title": "Result", "threshold": 100}
        for value in (99, 100):
            self.assertIsNone(followup(policy, {"ok": True, "value": value}))
        self.assertEqual(
            followup(policy, {"ok": True, "value": 101})["arguments"]["content"], "101"
        )
        with self.assertRaises(ValueError):
            followup(policy, {"ok": True, "done": False, "value": 101})

    @unittest.skipUnless(os.environ.get("LIFEMATE_DATA_ROOT"), "official kit required")
    def test_real_kit_replay_and_frozen_family_exclusion(self):
        program = """
import json,sys
from pathlib import Path
from v19_synthetic import digest
from v20_dependency_tasks import build
root,out=map(Path,sys.argv[1:])
held=out/'held'
held.mkdir()
(held/'tasks.json').write_text('[]')
(held/'freeze.json').write_text(json.dumps({'sha256':{'tasks.json':digest(held/'tasks.json')}}))
(held/'family-partition.json').write_text(json.dumps({'heldout_families':[]}))
catalog=root/'train/train_tools_catalog.json'
runtime=root/'train/zaic_tools'
r=build(catalog,runtime,held,out/'batch')
assert r['tasks']==r['execution_pass']==r['replay_hash_pass']==r['unique_requests']==50
assert r['conditional_write']==r['conditional_no_write']==5
assert not r['training_eligible'] and r['manual_audit_pass'] is None
tasks=json.loads((out/'batch/tasks.json').read_text())
for t in tasks[:30]:
    assert t['reference_results'][0]['contacts'][0]['phone'] not in t['visible_input']['request']
    assert len(t['visible_input']['context']['installed_apps'])==2
(held/'family-partition.json').write_text(json.dumps({'heldout_families':[tasks[0]['template_id']]}))
try:
    build(catalog,runtime,held,out/'blocked')
except ValueError as e:
    assert 'family collision' in str(e)
else:
    raise AssertionError('Frozen family accepted')
"""
        with tempfile.TemporaryDirectory() as temp:
            result = subprocess.run(
                [sys.executable, "-c", program, os.environ["LIFEMATE_DATA_ROOT"], temp],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
