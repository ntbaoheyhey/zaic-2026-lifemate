import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from v20_ambiguity_tasks import followup


class AmbiguityTasksTests(unittest.TestCase):
    def test_required_observation_selects_write_or_ask(self):
        policy = {
            "family": "calendar-cancel",
            "collection": "events",
            "match_key": "title",
            "match_value": "Meeting",
            "ask": ("calendar.cancel_event", "event_id"),
        }
        event = {"id": "observed-id", "title": "Meeting"}
        write = followup(policy, {"ok": True, "events": [event, {"title": "Other"}]})
        self.assertEqual(write["arguments"], {"event_id": "observed-id"})
        for matches in ([], [event, dict(event, id="different-id")]):
            ask = followup(policy, {"ok": True, "events": matches})
            self.assertEqual(ask["name"], "sys.ask_missing_info")
            self.assertEqual(
                ask["arguments"],
                {"tool_name": "calendar.cancel_event", "params": ["event_id"]},
            )
        with self.assertRaises(ValueError):
            followup(policy, {"ok": False})
        with self.assertRaises(KeyError):
            followup(policy, {"ok": True})

    @unittest.skipUnless(os.environ.get("LIFEMATE_DATA_ROOT"), "official kit required")
    def test_real_kit_pairs_require_lookup_and_reject_wrong_followup(self):
        program = """
import copy,json,sys
from pathlib import Path
from v19_synthetic import digest,load_runtime,verify
from v20_ambiguity_tasks import build,swapped_outcome
root,out=map(Path,sys.argv[1:]);held=out/'held';held.mkdir()
(held/'tasks.json').write_text('[]')
(held/'freeze.json').write_text(json.dumps({'sha256':{'tasks.json':digest(held/'tasks.json')}}))
(held/'family-partition.json').write_text(json.dumps({'heldout_families':[]}))
r=build(root/'train/train_tools_catalog.json',root/'train/zaic_tools',held,out/'batch')
assert r['tasks']==r['execution_pass']==r['replay_hash_pass']==r['swapped_verifier_rejected']==50
assert r['pairs']==r['unique_requests']==r['ask_rows']==25
assert r['match_counts']=={1:25,0:10,2:15} and not r['training_eligible']
tasks=json.loads((out/'batch/tasks.json').read_text());catalog=json.loads((out/'batch/catalog.json').read_text())
runtime=load_runtime(root/'train/zaic_tools')
ask=next(t for t in tasks if 'clarification_contract' in t)
outcome=swapped_outcome(ask,ask['reference_calls'][1:],catalog,runtime)
assert 'missing_required_read' in verify(ask,outcome,catalog)['reasons']
assert ask['clarification_contract']['optional_read_indices']==[]
(held/'family-partition.json').write_text(json.dumps({'heldout_families':[tasks[0]['family_lineage'][0]]}))
try:
 build(root/'train/train_tools_catalog.json',root/'train/zaic_tools',held,out/'blocked')
except ValueError as e:\n assert 'family collision' in str(e)
else:\n raise AssertionError('Renaming bypassed frozen exclusion')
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
