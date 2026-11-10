import copy
import os
import subprocess
import sys
import tempfile
import unittest

from v20_program_tasks import compose


class V20ProgramTests(unittest.TestCase):
    def test_composition_rejects_state_overlap_and_terminal_ask(self):
        first = {"source_apps": ["notes"], "reference_calls": []}
        with self.assertRaises(ValueError):
            compose(first, copy.deepcopy(first))
        first["reference_calls"] = [{"name": "sys.ask_missing_info"}]
        with self.assertRaises(ValueError):
            compose(first, {"source_apps": ["alarm"]})

    @unittest.skipUnless(os.environ.get("LIFEMATE_DATA_ROOT"), "official kit required")
    def test_train_apps_replay_history_and_frozen_input(self):
        program = r"""
import copy,json,sys
from pathlib import Path
from v20_program_tasks import build,execute
from v19_synthetic import digest,load_runtime,verify
root,out=map(Path,sys.argv[1:])
held=out/'held'
held.mkdir()
(held/'tasks.json').write_text('[]')
(held/'freeze.json').write_text(json.dumps({'sha256':{'tasks.json':digest(held/'tasks.json')}}))
(held/'family-partition.json').write_text(json.dumps({'heldout_families':['u2-grocery-1'],'train_families':[]}))
catalog=root/'train/train_tools_catalog.json'
runtime_path=root/'train/zaic_tools'
r=build(catalog,runtime_path,held,out/'batch','train45',60,1)
assert r['tasks']==r['execution_pass']==r['replay_hash_pass']==60
assert len(r['apps'])==45 and r['history']>0 and r['asks']>0 and r['no_call']>0
assert r['training_eligible'] is False and r['manual_audit_pass'] is None
tasks=json.loads((out/'batch/tasks.json').read_text())
for t in tasks:
 for app,visible in t['visible_input']['context']['installed_apps'].items():
  assert all(n.startswith(app+'.') for n in visible['tools'])
outcomes=json.loads((out/'batch/outcomes.json').read_text())
cat=json.loads(catalog.read_text())
runtime=load_runtime(runtime_path)
historical=next(t for t in tasks if t['visible_input']['history'])
h=historical['visible_input']['history'][-1]
assert h['tool_calls'][0] not in historical['reference_calls']
bad=copy.deepcopy(historical)
bad['visible_input']['history']=[]
try:
 execute(bad,cat,runtime)
except ValueError as e:
 assert 'ungrounded_id' in str(e)
else:
 raise AssertionError('Removing history must invalidate grounded opaque IDs')
t=next(t for t in tasks if not t['reference_calls'])
o=copy.deepcopy(outcomes[tasks.index(t)])
o['actual_calls'].append({'name':'notes.create','arguments':{'content':'not requested'}})
o['observations'].append({'action':o['actual_calls'][-1],'result':{'ok':True}})
assert 'intent_write_mismatch' in verify(t,o,cat)['reasons']
(held/'tasks.json').write_text('[{}]')
try:
 build(catalog,runtime_path,held,out/'stale','train45',60,2)
except ValueError as e:
 assert 'Frozen' in str(e)
else:
 raise AssertionError('Changed heldout bytes accepted')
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
