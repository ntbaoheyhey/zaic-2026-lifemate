"""Score the completed, pinned best-D A152 remeasurement on the Mac CPU."""
import base64
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path[:0] = ['scripts', 'src']
from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.run_io import atomic_json
from v20_score_g0 import collect_panel, rollout_metric
from v22_measurement import at_budget
from v22_results import append_results

bus = Path('outputs/handoff/v22')
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
intent_path = bus / 'v23A-D-best-current-asr-a152-plan.json'
intent = load(intent_path)
job = intent['job']
folder = Path('outputs/kaggle') / job / 'collected'
if not (folder / 'collection.json').exists():
    print(json.dumps({'job': job, 'status': 'WAITING_FOR_COLLECTION'}))
    raise SystemExit(0)
receipt = load(folder / 'collection.json')
plan_path = Path('outputs/kaggle') / job / 'launch/plan.local.json'
if not plan_path.exists():
    plan_path = Path('kaggle/jobs') / job / 'plan.local.json'
assert sha(plan_path) == intent['plan_sha256']
plan = load(plan_path)
for name in ['input-provenance.json', 'g1-spec.json', 'A152.jsonl', 'A152.traces.jsonl', 'A152.run.json']:
    assert receipt['files_sha256'][name] == sha(folder / name)
provenance = load(folder / 'input-provenance.json')
assert provenance['job'] == job and provenance['plan_sha256'] == sha(plan_path)
assert provenance['file_pins'] == plan['pins']
assert sha(folder / 'g1-spec.json') == plan['pins']['spec.json']
metadata = load(folder / 'A152.run.json')
assert metadata['status'] == 'complete' and metadata['samples'] == 152
assert metadata['watchdog_seconds'] == 50 and metadata['spec_sha256'] == plan['pins']['spec.json']
spec = load(folder / 'g1-spec.json')
assert spec['asr_sha256'] == intent['asr_selected_record']['files_sha256']
manifest = json.loads(base64.b64decode(plan['files']['g1-evaluation/manifest.json']))
ids = manifest['panels']['A152']
assert len(ids) == len(set(ids)) == 152
measured = collect_panel([folder / 'A152.jsonl'], ids)
assert measured['complete']
score_path = folder / 'A152.local-score.json'
if score_path.exists():
    score = load(score_path)
    assert score['artifacts_sha256'] == measured['artifacts_sha256']
else:
    root = Path.home() / 'Downloads/train+public_test'
    raw = {r['id']: r for r in read_jsonl(root / 'train/train.jsonl')}
    score = rollout_metric(measured, ids, root, raw, tools_from_catalog(root, 'train'), load_runtime(root, 'train'))
    atomic_json(score_path, score)
empty = sum(not r['tool_calls'] for r in measured['predictions'].values())
common = {'session': 'A', 'time': receipt['time'], 'job': job, 'arm': 'D1', 'checkpoint': 'D1-c120', 'sources_seen': 120, 'asr': 'W-PL', 'asr_epoch': 4, 'asr_sha256': intent['asr_selected_record']['sha256'], 'empty': empty, 'asr_dev_in_sample': True, 'collapse_alarm_only': True, 'score_receipt': str(score_path), 'score_sha256': sha(score_path)}
rows = [{**common, 'metric': 'A152@' + str(seconds), **at_budget(score, seconds)} for seconds in (50, 30)]
added = append_results(bus / 'RESULTS.jsonl', rows)
summary = {'job': job, 'status': 'MEASURED', 'empty': empty, 'at_50': at_budget(score, 50), 'at_30': at_budget(score, 30), 'asr_sha256': intent['asr_selected_record']['sha256'], 'previous_A152_at50': intent['selection'].get('A152_at50', 52.604427736006684), 'public_ranking_metric': False, 'collection_sha256': sha(folder / 'collection.json'), 'score_sha256': sha(score_path)}
atomic_json(bus / 'v23A-D-best-current-asr-a152-result.json', summary)
intent.update(status='MEASURED', result='outputs/handoff/v22/v23A-D-best-current-asr-a152-result.json')
atomic_json(intent_path, intent)
print(json.dumps({**summary, 'results_added': added}))
