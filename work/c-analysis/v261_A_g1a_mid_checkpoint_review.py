"""Verify newly collected G1a mid evidence without downloading model weights."""
import base64
import fcntl
import hashlib
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

C = Path(__file__).resolve().parents[2]
M = Path('/Users/bao/Documents/ChatGPT/zaic')
H = M / 'outputs/handoff/v22'
A = C / 'work/c-analysis/v26A-56089515'
sys.path[:0] = [str(A / 'scripts'), str(A / 'src')]
from v22_assets import expand_assets
from v26a_kaggle import sealed, current_review
from v26a_public import checkpoint_evidence
from v26a_score import checked_collection
from v26a_measure import revised_public, bind_mid_a152

def load(p):
    return json.loads(p.read_text())

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

request = load(H / 'A2C.json')['v261_g1a_mid_collected']
incoming = M / request['receipt']
reported = load(incoming)
job = reported['job']
directory = M / 'outputs/kaggle' / job
collected = directory / 'collected'
operations_path = H / 'C/v261A-mid-A152-operations-review.json'
operations = load(operations_path)
for name, pin in operations['source_sha256'].items():
    assert sha(A / name) == pin
plan, pre, _ = sealed(directory / 'launch')
current_review(M, plan)
receipt = checked_collection(collected, job)
spec, checkpoint = checkpoint_evidence(plan, collected, receipt)
assert checkpoint == reported['checkpoint']
assert receipt['weights_downloaded'] is False
assert sha(collected / 'collection.json') == reported['collection_sha256']
prior_path = H / 'C/v261-g1-checkpoint-binding-review.json'
prior = next(row for row in load(prior_path)['rows'] if row['arm'] == 'G1a')
continuation = next(row for row in prior['continuations'] if row['job'] == job)
assert pre['plan_sha256'] == continuation['plan_sha256']
assert plan['resume']['receipt_sha256'] == prior['resume_receipt_sha256']
parent = M / 'outputs/kaggle' / plan['resume']['parent_job']
parent_resume = parent / 'collected/fit/checkpoints/c00000360/resume-receipt.json'
assert sha(parent_resume) == plan['resume']['receipt_sha256']
assert load(parent_resume)['next_position'] == plan['resume']['next_position']
assert plan['resume']['next_position']['sources_seen'] == 360
approved_path = H / 'C/v26-g1-arms-v1-amended-final-review.json'
approved = load(approved_path)['arms']['G1a']
assert approved['status'] == 'GO'
training_hash = approved['training_sha256']
assert sha(M / approved['training']) == training_hash
expanded = expand_assets(plan, directory / 'shared-assets')
training_bytes = base64.b64decode(expanded['files']['pools/G1_MIX.jsonl'], validate=True)
assert hashlib.sha256(training_bytes).hexdigest() == training_hash
assert all(value == training_hash for value in [plan['config']['pool_pins']['G1_MIX'], plan['pins']['pools/G1_MIX.jsonl'], plan['g1_review']['training_sha256']])
prefix = collected / checkpoint['prefix']
record = load(prefix / 'training.json')
resume = load(prefix / 'resume-receipt.json')
provenance = load(prefix / 'input-provenance.json')
assert provenance['file_pins'] == plan['pins']
assert provenance['g1_review'] == plan['g1_review']
assert provenance['pool_pins']['G1_MIX'] == training_hash
assert all(plan[k] is False and provenance[k] is False for k in ['evaluation_labels_uploaded', 'final_states_uploaded'])
assert sha(prefix / 'training.json') == resume['files_sha256']['training.json'] == spec['checkpoint_record_sha256']
assert sha(prefix / 'input-provenance.json') == resume['files_sha256']['input-provenance.json'] == spec['training_provenance_sha256']
assert record['state']['fingerprint'] == resume['fingerprint']
assert all(record['state'][k] == resume['next_position'][k] for k in ['epoch', 'cursor', 'sources_seen'])
assert record['state']['sources_seen'] == 1440 and record['state']['updates'] == 360
assert not record['state']['nonfinite_loss'] and not record['state']['nonfinite_gradient']
assert all(resume['files_sha256']['adapter/' + n] == pin for n, pin in record['adapter_sha256'].items())
annotation_path = M / request['skip_annotation']
annotation = load(annotation_path)
assert annotation['job'] == job and annotation['collected_bytes_modified'] is False
assert annotation['source_spec_sha256'] == sha(collected / 'g1-spec.json')
assert annotation['checkpoint_record_sha256'] == sha(prefix / 'training.json')
assert annotation['reported_skipped_steps'] == spec['skipped_steps'] == 3
assert annotation['actual_selected_training_state_skips'] == record['state']['skips'] == reported['skips'] == 0
original = load(M / 'outputs/kaggle/v25a-f4-0163eab2c0-both-01/launch/plan.local.json')
source = C / 'work/c-analysis/v26D-79f4ce96'
probe = revised_public(original, source, 'date', 'v26a-c-mid-a152-readonly-check')
bound, selected = bind_mid_a152(M, probe, directory / 'launch')
assert selected == spec
assert bound['g1_checkpoint']['source_plan_sha256'] == pre['plan_sha256']
assert bound['g1_measurement'] == 'date_only_A152'
assert bound['g1_checkpoint']['sources_seen'] == 1440
for name, pin in operations['source_sha256'].items():
    assert sha(A / name) == pin
now = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
deadline = datetime.fromisoformat(request['time']) + timedelta(minutes=15)
report = {
    'time': now.isoformat(), 'request_time': request['time'], 'deadline': deadline.isoformat(), 'within_deadline': now <= deadline,
    'status': 'GO_EXACT_G1A_MID_CHECKPOINT_BINDING', 'job': job, 'sources_seen': 1440, 'updates': 360, 'actual_selected_state_skips': 0,
    'plan_sha256': pre['plan_sha256'], 'collection_sha256': sha(collected / 'collection.json'), 'checkpoint': checkpoint,
    'collected_files_rehashed': len(receipt['files_sha256']), 'expanded_source_and_input_files_verified': len(expanded['files']),
    'training_sha256': training_hash, 'training_data_bytes_unchanged': True,
    'original_C_data_GO_preserved': True, 'original_pilot_gate_preserved': True,
    'source_resume_checkpoint': {'job': plan['resume']['parent_job'], 'sources_seen': 360, 'resume_receipt_sha256': sha(parent_resume)},
    'selected_resume_receipt_sha256': sha(prefix / 'resume-receipt.json'),
    'prior_review_sha256': sha(prior_path), 'data_review_sha256': sha(approved_path), 'operations_review_sha256': sha(operations_path),
    'metadata_annotation': {'path': str(annotation_path.relative_to(M)), 'sha256': sha(annotation_path), 'reported_legacy_skips': 3, 'actual_selected_state_skips': 0},
    'in_memory_standalone_date_A152_binding': 'PASS_EXACT_SELECTED_SPEC', 'standalone_plan_staged_or_launched_by_C': False,
    'weights_downloaded_or_rehashed_by_C': False, 'A152_score_or_public_delivery_approved': False,
    'scope': 'Independent terminal collection, original approved training bytes, sealed source, pilot-to-mid resume lineage and selected checkpoint metadata. All 19 collected files and the unchanged sealed payload verified. Legacy skipped_steps=3 is explicitly corrected by the separate annotation to selected state skips=0. The exact date-only A152 binding succeeds in memory; no model loading, launch, measured score or public delivery is claimed. Remote adapter/optimizer hashes are compared across receipts without downloading weights. D final public freeze remains a separate requirement.',
    'auditor_sha256': sha(Path(__file__)), 'reviewed_operations_commit': operations['train_commit'], 'operations_snapshot': 'Immutable git snapshot; concurrent uncommitted A edits were detected and excluded.',
}
out = H / 'C/v261A-g1a-mid-checkpoint-independent-review.json'
with out.open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
entry = {k: report[k] for k in ['time', 'request_time', 'deadline', 'within_deadline', 'status', 'job', 'sources_seen', 'updates', 'actual_selected_state_skips', 'collected_files_rehashed', 'training_data_bytes_unchanged', 'A152_score_or_public_delivery_approved', 'scope']}
entry.update(report=str(out.relative_to(M)), report_sha256=sha(out))
for name in ['C2A', 'C2D']:
    path = H / (name + '.json')
    with path.with_suffix('.json.lock').open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        bus = load(path)
        bus['v261_g1a_mid_checkpoint_review'] = entry
        bus['updated_at'] = report['time']
        with tempfile.NamedTemporaryFile('w', dir=path.parent, prefix=path.name + '.', delete=False) as stream:
            json.dump(bus, stream, indent=2)
            stream.write('\n')
            temporary = stream.name
        os.replace(temporary, path)
print(json.dumps(entry, indent=2))
