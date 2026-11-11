import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from v20_counterfactual_tasks import followup


class CounterfactualTasksTests(unittest.TestCase):
    def test_followup_handles_threshold_and_ambiguous_notes(self):
        policy = {"family": "battery-branch", "threshold": 50}
        self.assertIsNone(followup(policy, {"ok": True, "battery": 49}))
        self.assertEqual(
            followup(policy, {"ok": True, "battery": 50})["name"], "robot_vacuum.start"
        )
        policy = {"family": "note-sms", "title": "Target", "phone": "0961111111"}
        note = {"title": "Target", "content": "The observed message"}
        action = followup(policy, {"ok": True, "notes": [note]})
        self.assertEqual(action["arguments"]["content"], note["content"])
        for notes in ([], [note, note]):
            with self.assertRaises(ValueError):
                followup(policy, {"ok": True, "notes": notes})

    @unittest.skipUnless(os.environ.get("LIFEMATE_DATA_ROOT"), "official kit required")
    def test_real_kit_pairs_replay_reject_swapped_actions_and_family_collision(self):
        program = """
import json,sys
from pathlib import Path
from v19_synthetic import digest
from v20_counterfactual_tasks import build
root,out=map(Path,sys.argv[1:])
held=out/'held'
held.mkdir()
(held/'tasks.json').write_text('[]')
(held/'freeze.json').write_text(json.dumps({'sha256':{'tasks.json':digest(held/'tasks.json')}}))
(held/'family-partition.json').write_text(json.dumps({'heldout_families':[]}))
report=build(root/'train/train_tools_catalog.json',root/'train/zaic_tools',held,out/'batch')
assert report['tasks']==report['execution_pass']==report['replay_hash_pass']==50
assert report['pairs']==report['unique_requests']==25
assert report['swapped_state_rejected']==50 and report['swapped_hash_rejected']==30
assert not report['training_eligible']
tasks=json.loads((out/'batch/tasks.json').read_text())
lineage=tasks[0]['family_lineage'][0]
(held/'family-partition.json').write_text(json.dumps({'heldout_families':[lineage]}))
try:
 build(root/'train/train_tools_catalog.json',root/'train/zaic_tools',held,out/'blocked')
except ValueError as e:\n assert 'family collision' in str(e)
else:
 raise AssertionError('Renaming bypassed frozen family exclusion')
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
