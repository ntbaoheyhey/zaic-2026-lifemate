"""Score the one new matched gold panel and reuse immutable audio metrics."""
import base64
import json
import os
import sys
from datetime import datetime
from pathlib import Path

repo = Path.cwd()
sys.path[:0] = [str(repo / 'scripts'), str(repo / 'src')]
from v2010_audio_gold import compare, digest, validate_rows
from v2010_g3 import checked_collection
from v20_score_g0 import collect_panel, rollout_metric, sha
from v20_g1_evaluate import inference_stack
from lifemate.data import read_jsonl, tools_from_catalog, load_runtime

load = lambda p: json.loads(Path(p).read_text())
job = 'v20-i22-paired-gold-01'
collected = repo / 'outputs/kaggle' / job / 'collected'
out = repo / 'outputs/handoff/v20/i22-paired-gold-01-verdict'
assert not out.exists(), 'Retain the existing paired verdict; never repeat scoring'
plan_path = repo / 'kaggle/jobs' / job / 'plan.local.json'
plan = load(plan_path)
checked_collection(collected)
collection, wall = load(collected / 'collection.json'), load(collected / 'wall-result.json')
assert collection['job'] == job and wall['exit_code'] == 0
assert max(collection['gpu_hours_actual'] * 3600, wall['elapsed_seconds']) <= plan['hard_wall_seconds'] == 6300
provenance = load(collected / 'input-provenance.json')
assert provenance['plan_sha256'] == sha(plan_path) and provenance['file_pins'] == plan['pins']
assert provenance['job'] == job
spec_path = collected / 'g1-spec.json'
spec = load(spec_path)
assert provenance['spec_sha256'] == sha(spec_path) == plan['pins']['spec.json']
decode = lambda name: base64.b64decode(plan['files'][name], validate=True)
rows = [json.loads(line) for line in decode('pairs/gold.jsonl').splitlines()]
audio_rows = [json.loads(line) for line in decode('g1-evaluation/audio.jsonl').splitlines()]
contract = json.loads(decode('pairs/contract.json'))
validate_rows(rows, audio_rows, spec, contract)
source_plan = repo / 'kaggle/jobs' / plan['source_audio_job'] / 'plan.local.json'
audio_collected = repo / 'outputs/kaggle' / plan['source_audio_job'] / 'collected'
assert sha(source_plan) == plan['source_audio_plan_sha256']
assert sha(audio_collected / 'collection.json') == plan['source_audio_collection_sha256']
assert sha(audio_collected / 'A152.jsonl') == plan['source_audio_predictions_sha256']
assert sha(audio_collected / 'g1-spec.json') == sha(spec_path)
checked_collection(audio_collected)
quality_path = repo / 'outputs/handoff/v20/i22-heldout-01-verdict/report.json'
retained = load(quality_path)
assert retained['status'] == 'I22_FAIL' and retained['g1_pass'] is False
assert retained['spec_sha256'] == sha(spec_path)
audio = retained['panels']['A152']
for filename, expected in audio['artifacts_sha256'].items():
    path = Path(filename)
    if not path.is_absolute():
        path = repo / path
    assert sha(path) == expected
ids = contract['ids']
predictions = collected / 'A152-gold.jsonl'
meta = load(predictions.with_suffix('.run.json'))
assert meta['panel'] == 'A152-gold' and meta['mode'] == 'gold' and meta['samples'] == 152
assert meta['status'] == 'complete' and meta['spec_sha256'] == sha(spec_path)
assert meta['pair_contract_sha256'] == plan['pins']['pairs/contract.json']
assert meta['fit_receipt'] == digest(spec) and meta['stack'] == inference_stack(spec)
assert meta['alpha'] == spec['alpha']
measured = collect_panel([predictions], ids)
for trace in measured['traces'].values():
    assert trace.get('fit_receipt') == digest(spec) or trace.get('timed_out') or trace.get('execution_error')
root = Path(os.environ['LIFEMATE_DATA_ROOT'])
raw = {r['id']: r for r in read_jsonl(root / 'train/train.jsonl')}
gold = rollout_metric(measured, ids, root, raw, tools_from_catalog(root, 'train'), load_runtime(root, 'train'))
result = compare(gold, audio)
result.update(job=job, time=datetime.now().astimezone().isoformat(),
              plan_sha256=sha(plan_path), spec_sha256=sha(spec_path),
              source_audio_quality_sha256=sha(quality_path),
              gpu_hours_actual=collection['gpu_hours_actual'],
              cap_hours=1.75, original_verdict='I22_FAIL', original_training='I18_STOP')
out.mkdir(parents=True)
(out / 'gold.json').write_text(json.dumps(gold, indent=2) + '\n')
result['gold_quality_sha256'] = sha(out / 'gold.json')
(out / 'report.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result))
