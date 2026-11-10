import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from v19_paraphrase import validate_variants
from v20_teacher import collect, public_task, rewrite_request, run


class V20TeacherTests(unittest.TestCase):
    def task(self):
        return {
            "id": "example",
            "app": "notes",
            "runtime_panel": "train",
            "visible_input": {
                "context": {},
                "history": [],
                "request": 'Ghi chú "Hẹn gặp Mai" vào ngày 2026-08-12, 2 lần.',
            },
            "initial_state": {"notes": {}},
            "reference_calls": [],
            "reference_results": [],
            "reference_hash": "private-oracle",
            "template_id": "example-family",
        }

    def test_teacher_export_excludes_oracle_and_is_independent(self):
        task = self.task()
        exported = public_task(task)
        self.assertNotIn("reference", json.dumps(exported))
        self.assertEqual(len(exported), 5)
        exported["initial_state"]["notes"]["extra"] = True
        self.assertEqual(task["initial_state"], {"notes": {}})

    def test_rewrite_preserves_quoted_content_dates_and_numbers(self):
        task = self.task()
        row = rewrite_request(task)
        changed = task["visible_input"]["request"].replace("Mai", "Lan")
        valid = "Xin " + task["visible_input"]["request"]
        kept, rejected = validate_variants(row, json.dumps([changed, valid]))
        self.assertEqual(kept, [valid])
        self.assertIn("0:changed_slot", rejected)
        changed = valid.replace("2 lần", "3 lần")
        kept, _ = validate_variants(row, json.dumps([changed, valid]))
        self.assertEqual(kept, [valid])

    def test_trajectory_only_run_omits_rewrites_and_verifies_locally(self):
        task = self.task()
        outcome = {
            "id": task["id"],
            "completed": True,
            "actual_calls": [],
            "observations": [],
            "state_hash": task["reference_hash"],
        }
        backend, runtime = Mock(), Mock()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            bundle = root / "bundle"
            (bundle / "train").mkdir(parents=True)
            (bundle / "train/catalog.json").write_text('{"apps":[]}')
            (bundle / "tasks.json").write_text(json.dumps([public_task(task)]))
            (bundle / "teacher.json").write_text("{}")
            with (
                patch.dict(os.environ),
                patch("v20_teacher.VllmTeacher", return_value=backend),
                patch("v20_teacher.runtime_at", return_value=runtime),
                patch("v20_teacher.solve", return_value=outcome) as solver,
            ):
                run(bundle, "unused-model", root / "run", trajectories_only=True)
            backend.complete.assert_not_called()
            self.assertEqual(solver.call_args.kwargs, {"policy": "grounded"})
            self.assertFalse((bundle / "rewrite-requests.json").exists())
            record = json.loads((root / "run/attempts.jsonl").read_text())
            self.assertTrue(record["rewrite"]["skipped"])
            reference = root / "reference.json"
            reference.write_text(json.dumps([task]))
            with (
                patch("v20_teacher.runtime_at", return_value=runtime),
                patch(
                    "v20_teacher.verify_trajectory",
                    return_value={"accepted": True, "reasons": []},
                ) as verify,
                patch("v20_teacher.validate_variants") as wording,
            ):
                report = collect(
                    reference, root / "run/attempts.jsonl", bundle, root / "verdict"
                )
            verify.assert_called_once()
            wording.assert_not_called()
            self.assertEqual(report["verified_trajectories"], 1)
            self.assertEqual(report["locked_rewrites_quarantined"], 0)
            self.assertEqual(
                report["rewrite_manual_audit"], "not requested; no rewrites generated"
            )

    @unittest.skipUnless(os.environ.get("LIFEMATE_DATA_ROOT"), "official kit required")
    def test_both_runtime_registries_and_local_replay(self):
        program = r"""
import copy,json,sys
from pathlib import Path
from v20_teacher import runtime_at,verify_trajectory
root=Path(sys.argv[1])
for panel,split,action in [
 ('train','train',{'name':'notes.create','arguments':{'content':'Nội dung mẫu'}}),
 ('public','public_test',{'name':'grocery.search','arguments':{'query':'sữa'}}),
]:
 runtime=runtime_at(root/split/'zaic_tools',panel)
 catalog=json.loads((root/split/(split+'_tools_catalog.json')).read_text())
 initial={'_meta':{'tools':[action['name']],'current_time':'2026-08-01T08:00:00+07:00'},'notes':{'notes':[]},'grocery':{'products':[]}}
 env=runtime.Session('invented-test',copy.deepcopy(initial),catalog)
 result=env.call(action['name'],action['arguments']);assert result['ok'],result
 task={'id':'invented-test','initial_state':initial,'visible_input':{'history':[]},'reference_calls':[action],'reference_results':[result],'reference_hash':env.get_state_hash()}
 outcome={'completed':True,'actual_calls':env.get_tool_calls(),'state_hash':env.get_state_hash(),'observations':[{'action':action,'result':result}]}
 assert verify_trajectory(task,outcome,catalog,runtime)['accepted']
 corrupted=copy.deepcopy(outcome);corrupted['observations'][0]['result']['extra']='fabricated'
 assert not verify_trajectory(task,corrupted,catalog,runtime)['accepted']
 if panel=='train':
  wrong=copy.deepcopy(task);wrong['reference_calls']=[];wrong['reference_results']=[]
  assert 'intent_write_mismatch' in verify_trajectory(wrong,outcome,catalog,runtime)['reasons']
assert runtime_at(root/'train/zaic_tools','train').APPS is not runtime_at(root/'public_test/zaic_tools','public').APPS
"""
        result = subprocess.run(
            [sys.executable, "-c", program, os.environ["LIFEMATE_DATA_ROOT"]],
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
