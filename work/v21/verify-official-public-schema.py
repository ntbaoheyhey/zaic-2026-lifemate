"""Read-only official call-schema verification; preserve the frozen S2 rule."""
import argparse
import hashlib
import importlib.util
import json
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path[:0] = [str(Path.cwd() / 'scripts'), str(Path.cwd() / 'src')]
from submission_format import public_inputs, read_rows, validate_rows
from submission_entrypoint import validate_predictions

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--root', type=Path, default=os.environ.get('LIFEMATE_DATA_ROOT'))
parser.add_argument('--predictions', type=Path, required=True)
parser.add_argument('--traces', type=Path, required=True)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
assert args.root and not args.output.exists(), 'Keep any existing verification'
ids, shape, catalog = public_inputs(args.root)
predictions, traces = read_rows(args.predictions), read_rows(args.traces)
assert len(ids) == 634
format_result = validate_rows(predictions, ids, shape, catalog)
journal = validate_predictions(predictions, traces, ids)
source = args.root / 'public_test/zaic_tools/validate.py'
spec = importlib.util.spec_from_file_location('official_call_validation', source)
official = importlib.util.module_from_spec(spec)
spec.loader.exec_module(official)
inputs = {row['id']: row for row in read_rows(args.root / 'public_test/public_test.jsonl')}
trace_by_id = {row['id']: row for row in traces}
frozen = set(json.loads(Path('work/v2010-i22-fallback/s2-control.json').read_text())['frozen_ids'])
total_calls = invalid = frozen_invalid = comparable = disagreements = unknown = 0
for row in predictions:
    allowed = {'sys.ask_missing_info'} | {
        name for app in inputs[row['id']]['context']['installed_apps'].values()
        for name in app.get('tools', [])
    }
    checked = official.schema_validate(row['tool_calls'], catalog, allowed)
    total_calls += len(checked)
    invalid += sum(not call['ok'] for call in checked)
    if row['id'] in frozen:
        frozen_invalid += sum(not call['ok'] for call in checked)
    recorded = [step for step in trace_by_id[row['id']]['trace'] if 'executed' in step]
    if len(recorded) != len(checked):
        unknown += len(checked)
        continue
    for check, step in zip(checked, recorded):
        comparable += 1
        disagreements += (not check['ok']) != bool(step.get('validation_error'))
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
report = {
    'time': datetime.now().astimezone().isoformat(),
    'samples': len(predictions), 'format': format_result, 'journal': journal,
    'official_validator_sha256': sha(source),
    'predictions_sha256': sha(args.predictions), 'traces_sha256': sha(args.traces),
    'actual_calls_checked': total_calls,
    'recorded_call_schema_rejections': invalid, 'frozen160_recorded_call_schema_rejections': frozen_invalid,
    'controller_prevalidation_rejections': sum(bool(step.get('validation_error')) for row in traces for step in row['trace']),
    'trace_calls_compared': comparable, 'trace_schema_disagreements': disagreements,
    'calls_without_full_generation_trace': unknown,
    'new_inference': False, 'predictions_changed': False,
    'frozen_s2_rule_changed': False, 'public_ready': False,
}
args.output.parent.mkdir(parents=True, exist_ok=True)
args.output.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report))
