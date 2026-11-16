"""Score the existing standalone evaluation; no network or model execution."""
import base64
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, 'scripts')
from v20_score_g1 import score
from v208_fit import epoch_one_gate
from v208_g1_eval_worker import validate_plan

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

job = 'v20-g1-b02-i10-eval-03'
collected = Path('outputs/kaggle') / job / 'collected'
plan_path = Path('kaggle/jobs') / job / 'plan.local.json'
output = Path('outputs/handoff/v20/g1-b02-i10-eval-03-verdict')
assert not output.exists(), 'Already scored; never overwrite a verdict'
plan = json.loads(plan_path.read_text())
validate_plan(plan)
provenance = json.loads((collected/'input-provenance.json').read_text())
assert provenance['job'] == job
assert provenance['plan_sha256'] == sha(plan_path)
assert provenance['file_pins'] == plan['pins']
assert provenance['training'] is False
assert provenance['evaluation_labels_uploaded'] is False
assert provenance['final_states_uploaded'] is False
assert provenance['single_gpu_per_process'] is True
spec_path = collected/'g1-spec.json'
assert spec_path.read_bytes() == base64.b64decode(plan['files']['spec.json'])
assert sha(spec_path) == plan['pins']['spec.json'] == provenance['spec_sha256']
spec = json.loads(spec_path.read_text())
parent = Path('outputs/kaggle') / plan['parent_job'] / 'collected'
assert sha(parent/'input-provenance.json') == spec['training_provenance_sha256']
assert sha(parent/spec['checkpoint_record']) == spec['checkpoint_record_sha256']
assert spec['checkpoint_complete'] is True
collection = json.loads((collected/'collection.json').read_text())
assert collection['job'] == job and collection['cap_pass'] is True
for name, expected in collection['files_sha256'].items():
    assert sha(collected/name) == expected, name
parent_collection = json.loads((parent/'collection.json').read_text())
total_hours = parent_collection['gpu_hours_actual'] + collection['gpu_hours_actual']
assert total_hours <= 12
report = score(collected, 'outputs/handoff/v20/g1-evaluation-input-01',
               '/Users/bao/Downloads/train+public_test', spec_path, output)
early = epoch_one_gate(report['panels']['H150'], report['panels']['A152'])
decision = {
    'job': job,
    'parent_job': plan['parent_job'],
    'status': report['status'],
    'early_gate': early,
    'parent_plus_eval_gpu_hours': total_hours,
    'original_12h_remaining': 12-total_hours,
    'evaluation_gpu_hours': collection['gpu_hours_actual'],
    'plan_sha256': sha(plan_path),
    'collection_sha256': sha(collected/'collection.json'),
    'quality_report_sha256': sha(output/'report.json'),
    'g3_recipe_eligible': report['g3_recipe_eligible'],
    'public_candidate': report['public_candidate'],
    'promotion': False,
    'panels': {k: {field: value.get(field) for field in
               ['complete','expected','score','execution_errors','timeouts','mean_seconds']}
               for k, value in report['panels'].items()},
}
(output/'decision.json').write_text(json.dumps(decision, indent=2)+'\n')
print(json.dumps(decision), flush=True)
