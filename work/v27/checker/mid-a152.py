"""Independently derive G1a mid A152 from raw child and matched parent outputs."""
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(repo / 'scripts'), str(repo / 'src')]
import kaggle_claims
sys.path.insert(0, str(repo / '.worktrees/train/scripts'))
from v26a_score import checked_collection, score
from v26a_training_plan import sha
from lifemate.run_io import atomic_json

job, parent = 'v26a-g1a-mid-a152-01', 'v26a-f4-date-a152-01'
dest = repo / 'work/v27/checker'
data = Path.home() / 'Downloads/train+public_test'
evaluation = dest / 'evaluation'
parent_output = dest / 'v27-mid-parent-fresh.json'
child_output = dest / 'v27-mid-child-fresh.json'
score(repo, parent, data, evaluation, parent_output)
score(repo, job, data, evaluation, child_output, parent_score=parent_output)
p, c = (json.loads(path.read_text()) for path in (parent_output, child_output))
assert c['samples'] == p['samples'] == 152 and c['status'] == p['status'] == 'MEASURED'
assert c['stack'] == p['stack'] and c['g1_checkpoint']['sources_seen'] == 1440
assert c['stack']['controller']['date_table'] is True
assert not c['stack']['controller']['recover_empty_search']
delta = c['value'] - p['value']
claims = json.loads((repo / 'outputs/handoff/kaggle-claims.json').read_text())['claims']
pins = {}
for name in (job, parent):
    directory = repo / 'outputs/kaggle' / name
    collection = checked_collection(directory / 'collected', name)
    claim = next(r for r in claims if r['job'] == name)
    assert claim['status'] == 'done'
    assert collection['kernel_slug'] == claim['kernel_slug']
    assert collection['notebook_version'] == claim['notebook_version'] == 1
    pins[name] = {'collection_sha256': sha(directory / 'collected/collection.json'),
                  'plan_sha256': sha(directory / 'launch/plan.local.json')}
result = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
          'verdict': 'GO' if delta >= -1.0 else 'NO-GO',
          'scope': 'Exact G1a c1440 date-only A152 measurement; no public delivery approval.',
          'job': job, 'parent_job': parent, 'value': c['value'], 'parent_value': p['value'],
          'delta_unrounded': delta, 'samples': 152, 'empty': c['empty'],
          'source_checkpoint': c['g1_checkpoint'], 'pins': pins,
          'producer_metric_read': False, 'raw_child_and_parent_reexecuted': True,
          'child_report_sha256': sha(child_output), 'parent_report_sha256': sha(parent_output),
          'script_sha256': sha(Path(__file__)),
          'public_delivery': 'NO-GO remains: existing public has56 T4 samples over27.5s (limit48)'}
target = repo / 'outputs/handoff/v22/C/v27C-g1a-mid-A152.json'
assert not target.exists()
atomic_json(target, result)
print(json.dumps({k: result[k] for k in ('verdict', 'value', 'parent_value', 'delta_unrounded', 'public_delivery')}))
