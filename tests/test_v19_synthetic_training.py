import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from v19_synthetic_training import build_training_rows, render_complete


class SyntheticTrainingTests(unittest.TestCase):
    def test_context_overflow_and_generation_reserve_reject_whole_source(self):
        class Tokenizer:
            def encode(self, text, **kwargs):
                return list(map(ord, text))

            def decode(self, tokens):
                return "".join(map(chr, tokens))

        for size in (16384, 16383, 16129):
            row = {
                "step": 0,
                "terminal": True,
                "prompt": "p" * size,
                "completion": "\x00",
                "prompt_tokens": size,
                "completion_tokens": 1,
                "total_tokens": size + 1,
            }
            with (
                patch("v19_synthetic_training.step_examples", return_value=[row]),
                self.assertRaisesRegex(ValueError, "context limit"),
            ):
                render_complete({"steps": []}, {}, Tokenizer(), {0})

    def test_batch_refuses_missing_extra_duplicate_and_existing_sources(self):
        tasks = [{"id": "synthetic-1", "app": "pantry"}]
        for candidates, outcomes, forbidden in (
            (tasks, [], set()),
            (tasks, [{"id": "synthetic-2"}], set()),
            (tasks, [{"id": "synthetic-1"}] * 2, set()),
            (tasks * 2, [{"id": "synthetic-1"}], set()),
            (tasks, [{"id": "synthetic-1"}], {"synthetic-1"}),
        ):
            with (
                self.subTest(outcomes=outcomes, forbidden=forbidden),
                self.assertRaises(ValueError),
            ):
                build_training_rows(
                    candidates,
                    outcomes,
                    {},
                    None,
                    None,
                    {0},
                    forbidden_ids=forbidden,
                )

    def test_batch_retains_complete_sources_and_accounts_for_all_rejections(self):
        tasks = [
            {"id": sid, "app": app}
            for sid, app in (("good", "pantry"), ("bad", "pantry"), ("long", "recipes"))
        ]
        outcomes = list(reversed(tasks))
        complete = [{"id": "good:0"}, {"id": "good:1"}]

        def verification(task, *_):
            reasons = ["incomplete"] if task["id"] == "bad" else []
            return {"accepted": not reasons, "reasons": reasons}

        with (
            patch("v19_synthetic_training.verify", side_effect=verification),
            patch(
                "v19_synthetic_training.verified_trajectory",
                side_effect=lambda task, *a: task,
            ),
            patch(
                "v19_synthetic_training.render_complete",
                side_effect=[complete, ValueError("context limit")],
            ),
        ):
            rows, report = build_training_rows(
                tasks,
                outcomes,
                {"apps": []},
                None,
                None,
                {0},
                forbidden_ids={"heldout"},
            )
        self.assertEqual(rows, complete)
        self.assertEqual(report["retained_sources"], 1)
        self.assertEqual(report["rejected_sources"], 2)
        self.assertEqual(report["decisions"], 2)
        self.assertEqual(report["attempted_by_app"], {"pantry": 2, "recipes": 1})
        self.assertEqual(report["retained_by_app"], {"pantry": 1})
        self.assertEqual(
            [x["reasons"] for x in report["attempts"]],
            [[], ["incomplete"], ["context limit"]],
        )

    @unittest.skipUnless(
        os.environ.get("LIFEMATE_DATA_ROOT"), "official runtime required"
    )
    def test_reference_conversion_and_corrupt_observation_refusal(self):
        code = r"""
import copy,json,sys
from pathlib import Path
from v19_synthetic import canonical,load_runtime,prepare,solve
from v19_synthetic_training import verified_trajectory
root,bundle=map(Path,sys.argv[1:])
prepare(root/'public_test_tools_catalog.json',root/'zaic_tools',bundle)
runtime=load_runtime(bundle/'zaic_tools')
catalog=json.loads((bundle/'catalog.json').read_text())
tasks=json.loads((bundle/'tasks.json').read_text())
class Backend:
 def __init__(self,task):
  self.replies=iter(['<tool_call>'+canonical(c)+'</tool_call>' for c in task['reference_calls']]+['Done.'])
 def complete(self,*args):return next(self.replies)
def factory(task):return runtime.Session(task['id'],copy.deepcopy(task['initial_state']),catalog)
for task in tasks:
 outcome=solve(task,catalog,factory(task),Backend(task),'grounded')
 before=canonical([task,outcome])
 trajectory=verified_trajectory(task,outcome,catalog,factory)
 heldout=copy.deepcopy(task)
 heldout['purpose']='heldout_never_train'
 try:
  verified_trajectory(heldout,outcome,catalog,factory)
 except ValueError:
  pass
 else:
  raise AssertionError('Held-out U11 source reached training conversion')
 assert canonical([task,outcome])==before
 assert trajectory['item']==task['visible_input']
 assert trajectory['steps']==outcome['observations']
 assert set(trajectory)=={'id','item','steps'}
 assert 'reference_hash' not in canonical(trajectory)
 assert 'reference_calls' not in canonical(trajectory)
 assert 'initial_state' not in canonical(trajectory)
 # A forged persisted accepted flag cannot bypass the unchanged verifier.
 for kind in ('incomplete','wrong_id','missing_terminal','fake_result','changed_call'):
  broken=copy.deepcopy(outcome)
  broken['verification']={'accepted':True,'reasons':[]}
  if kind=='incomplete':broken['completed']=False
  elif kind=='wrong_id':broken['id']='public-forbidden'
  elif kind=='missing_terminal':broken['generations'].pop()
  elif kind=='fake_result':broken['observations'][-1]['result']['fabricated']=True
  else:broken['actual_calls']=[]
  try:verified_trajectory(task,broken,catalog,factory)
  except ValueError:pass
  else:raise AssertionError((task['id'],kind))
print('44 complete conversions and220 corruption refusals passed')
"""
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    code,
                    str(Path(os.environ["LIFEMATE_DATA_ROOT"]) / "public_test"),
                    str(Path(directory) / "bundle"),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
