"""Score a collected matched A152, then separately recompute from raw train outputs."""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / 'scripts'), str(root / 'src'), str(root / '.worktrees/v26d/scripts')]
from v26a_score import score, checked_collection
from v26a_training_plan import sha
from v20_score_g0 import collect_panel, rollout_metric
from v22_measurement import at_budget
from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.run_io import atomic_json

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('job')
parser.add_argument('--checker', action='store_true')
parser.add_argument('--attempt', type=int, default=1)
args = parser.parse_args()
assert args.attempt >= 1
directory = root / 'outputs/kaggle' / args.job
plan = json.loads((directory / 'launch/plan.local.json').read_text())
parent_job = plan['g1_matched_parent_job']
data = Path.home() / 'Downloads/train+public_test'
evaluation = root / 'work/v27/checker/evaluation'
if not args.checker:
    parent_path = root / 'outputs/kaggle' / parent_job / 'A152.score.json'
    output = directory / 'A152.score.json'
    print(json.dumps(score(root, args.job, data, evaluation, output, parent_score=parent_path)))
else:
    suffix = '' if args.attempt == 1 else f'-r{args.attempt:02d}'
    dest = root / 'work/v27/checker/final-a152' / (args.job + suffix)
    dest.mkdir(parents=True, exist_ok=True)
    parent_dir = root / 'outputs/kaggle' / parent_job
    from v26_results import checked_collection as checked_parent
    _, parent_pre, _ = checked_parent(root, parent_job)
    spec = parent_pre['checkpoint_spec']
    manifest = evaluation / 'manifest.json'
    assert sha(manifest) == spec['evaluation_manifest_sha256']
    ids = json.loads(manifest.read_text())['panels']['A152']
    paths = [parent_dir / f'collected/p{i}/A152.jsonl' for i in (0, 1)]
    panel = collect_panel(paths, ids)
    assert panel['complete']
    metric = rollout_metric(panel, ids, data,
        {r['id']: r for r in read_jsonl(data / 'train/train.jsonl')},
        tools_from_catalog(data, 'train'), load_runtime(data, 'train'))
    parent = {'job': parent_job, 'spec': spec, 'at_50': at_budget(metric, 50),
        'source_overlay_sha256': parent_pre['source_overlay_sha256'],
        'collection_sha256': sha(parent_dir / 'collected/collection.json')}
    parent['score'] = parent['at_50']['value']
    parent_path = dest / 'parent-raw-score.json'
    atomic_json(parent_path, parent)
    child_path = dest / 'child-raw-score.json'
    score(root, args.job, data, evaluation, child_path, parent_score=parent_path)
    child = json.loads(child_path.read_text())
    receipt = checked_collection(directory / 'collected', args.job)
    claim = next(c for c in json.loads((root / 'outputs/handoff/kaggle-claims.json').read_text())['claims'] if c['job'] == args.job)
    assert claim['status'] == 'done' and claim['kernel_slug'] == receipt['kernel_slug']
    gate = child['matched_parent_gate']
    result = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
        'verdict': 'GO' if gate['verdict'] == 'PASS' else 'NO-GO', 'job': args.job,
        'scope': 'Matched A152 measurement only; no public score or ship selection.',
        'value': child['value'], 'parent_job': parent_job, 'parent_value': parent['score'],
        'delta_unrounded': gate['delta'], 'samples': child['samples'],
        'collection_sha256': sha(directory / 'collected/collection.json'),
        'plan_sha256': sha(directory / 'launch/plan.local.json'),
        'g1_matched_public': plan['g1_matched_public'],
        'child_report_sha256': sha(child_path), 'parent_report_sha256': sha(parent_path),
        'raw_child_and_parent_reexecuted': True, 'producer_metrics_read': False}
    target = root / 'outputs/handoff/v22/C' / ('v27C-' + args.job + '.json')
    assert not target.exists()
    atomic_json(target, result)
    print(json.dumps(result))
