"""Re-derive the matched F5 recovery+date reference from collected raw outputs."""
import base64
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(repo / '.worktrees/v26d/scripts'), str(repo / 'scripts'), str(repo / 'src')]
from v20_score_g0 import collect_panel, rollout_metric
from v22_measurement import at_budget
from v26_results import checked_collection, controller_review, sha
from v26_measure import OVERLAYS
from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.run_io import atomic_json

job = 'v26d-f5-a152-recovery-date-v27-01'
directory, pre, collection = checked_collection(repo, job)
claim = next(c for c in json.loads((repo / 'outputs/handoff/kaggle-claims.json').read_text())['claims'] if c['job'] == job)
assert claim['status'] == 'done' and collection['kernel_slug'] == claim['kernel_slug']
assert collection['notebook_version'] == claim['notebook_version'] == 1
plan = json.loads((directory / 'launch/plan.local.json').read_text())
commit = '453ae9f1f3cafd4485cefbbfa2f75db458786f77'
for name in OVERLAYS:
    expected = subprocess.check_output(['git', 'show', commit + ':' + name], cwd=repo)
    import hashlib
    assert hashlib.sha256(expected).hexdigest() == plan['pins'][name] == pre['source_overlay_sha256'][name]
archived = repo / 'outputs/handoff/v22/C/v26D-D1-independent-review.json'
rule, _ = controller_review(repo, commit, archived, sha(archived))
assert rule['status'] == 'GO'
spec = pre['checkpoint_spec']
for training in ('v26a-g1d-final-01', 'v26a-g1g-final-01'):
    parent = json.loads((repo / f'outputs/kaggle/{training}/launch/plan.local.json').read_text())['init_spec']
    for key in ('job', 'adapter_sha256', 'checkpoint_record_sha256', 'asr_sha256',
                'base_sha256', 'evaluation_manifest_sha256', 'alpha'):
        assert parent[key] == spec[key]
assert spec['controller']['recover_empty_search'] is True and spec['controller']['date_table'] is True
assert spec['controller']['untranslated_fallback'] is False and spec['controller']['max_recovery_calls'] == 3
manifest_path = repo / 'work/v27/checker/evaluation/manifest.json'
assert sha(manifest_path) == spec['evaluation_manifest_sha256']
ids = json.loads(manifest_path.read_text())['panels']['A152']
paths = [directory / f'collected/p{i}/A152.jsonl' for i in (0, 1)]
for i, path in enumerate(paths):
    assert [r['id'] for r in read_jsonl(path)] == ids[i * 76:(i + 1) * 76]
    run = json.loads(path.with_suffix('.run.json').read_text())
    assert run['status'] == 'complete' and run['samples'] == 76 and run['watchdog_seconds'] == 50
data = Path.home() / 'Downloads/train+public_test'
panel = collect_panel(paths, ids)
assert panel['complete']
metric = rollout_metric(panel, ids, data,
                        {r['id']: r for r in read_jsonl(data / 'train/train.jsonl')},
                        tools_from_catalog(data, 'train'), load_runtime(data, 'train'))
assert metric['complete'] and len(metric['details']) == 152
out = repo / 'outputs/handoff/v22/C/v27C-F5-matched-reference-A152.json'
assert not out.exists()
report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'verdict': 'GO',
          'job': job, 'at_50': at_budget(metric, 50), 'at_30': at_budget(metric, 30),
          'source_commit': commit, 'source_overlay_sha256': pre['source_overlay_sha256'],
          'spec': spec, 'collection_sha256': sha(directory / 'collected/collection.json'),
          'plan_sha256': sha(directory / 'launch/plan.local.json'),
          'initializer_bindings_verified': ['G1d', 'G1g'], 'producer_score_read': False,
          'scope': 'Raw152-sample matched F5 recovery+date reference for G1d/G1g evaluation. Reference only; untrained F5 date_table is not a delivery candidate.',
          'script_sha256': sha(Path(__file__))}
atomic_json(out, report)
print(json.dumps({k: report[k] for k in ('verdict', 'job', 'at_50', 'at_30', 'scope')}))
