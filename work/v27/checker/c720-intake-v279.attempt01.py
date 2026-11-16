"""Independently bind the c720 intent to B's immutable public/score/export evidence."""
import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[3]
bus = root / 'outputs/handoff/v22'
out = root / 'outputs/release/v27-g1d-c720/intake-v279'
target = bus / 'C/v27C-c720-intake-v279.json'
assert not target.exists()


def load(path):
    return json.loads(path.read_text())


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


proposal = load(out / 'LB2A.snapshot.json')
intent = load(out / 'intent.json')
assert sha(out / 'LB2A.snapshot.json') == intent['proposal_sha256']
assert proposal['candidate_job'] == 'v27lb-g1d-c720-public-01'
assert proposal['public_score'] == 58.33 and proposal['public_score'] - 57.65 >= 0.5
assert proposal['checker'] == 'GO' and not proposal['final_selection']
binding_path = root / proposal['binding_receipt']
binding = load(binding_path)
assert sha(binding_path) == proposal['binding_receipt_sha256']
assert binding['verdict'] == 'GO' and binding['separate_checker']
assert binding['job'] == proposal['candidate_job']
assert sha(root / binding['file']) == sha(root / proposal['file']) == proposal['sha256'] == binding['sha256']
assert binding['kit_validation']['samples'] == 634 and binding['kit_validation']['kit_validation_exit'] == 0
assert binding['counters']['timeouts_at_50s'] == proposal['timeouts50'] == 0
assert binding['counters']['samples_over_27_5s_on_t4'] == proposal['t4_slow'] == 62
assert binding['A152']['delta'] == proposal['a152_delta']
assert binding['checkpoint'] == proposal['checkpoint']
assert binding['spec']['controller'] == proposal['config']
assert binding['source_commit'] == proposal['controller_commit'] == '453ae9f1f3cafd4485cefbbfa2f75db458786f77'
score_path = root / 'outputs/public/v27lb-g1d-c720-public-01.score.json'
score = load(score_path)
score_check_path = root / proposal['score_receipt']
score_check = load(score_check_path)
assert sha(score_check_path) == proposal['score_receipt_sha256']
assert score_check['verdict'] == 'GO' and score_check['separate_checker']
row, = [row for row in score_check['records'] if row['job'] == proposal['candidate_job']]
assert row['receipt_sha256'] == sha(score_path)
assert row['score'] == score['public_score'] == proposal['public_score']
assert score['submission_confirmed'] and score['sha256'] == proposal['sha256']
assert score['spec'] == binding['spec'] and score['checkpoint'] == proposal['checkpoint']
assert sha(root / score['user_report_copy']) == score['user_report_sha256']
weights = proposal['weights_source']
plan = load(root / weights['export_plan'])
pre = load(root / weights['export_preflight'])
plan_review_path = root / weights['export_plan_checker']
plan_review = load(plan_review_path)
assert plan_review['verdict'] == 'GO'
assert plan['job'] == proposal['export_job'] == 'v27lb-g1d-c720-merge-01'
assert plan['session'] == 'V27LB' and not plan['training']
assert plan['spec'] == binding['spec'] and plan['spec']['alpha'] == 1
assert pre['public_sha256'] == proposal['sha256'] and pre['binding_sha256'] == sha(binding_path)
folder = (root / weights['export_plan']).parent
for name, key in [('plan.local.json', 'plan_sha256'), ('preflight.json', 'preflight_sha256'),
                  ('source/release.json', 'source_release_sha256'), ('notebook.ipynb', 'notebook_sha256')]:
    assert sha(folder / name) == plan_review[key]
raw_collection = root / 'outputs/kaggle/v27lb-g1d-c720-public-01/collected/collection.json'
assert sha(raw_collection) == binding['collection_sha256']
assert not load(bus / 'A2B.json').get('final_llm')
record = {
    'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'verdict': 'GO',
    'separate_checker': True, 'candidate_job': proposal['candidate_job'],
    'scope': 'Rolling c720 candidate binding and lightweight preparation only; no export-result, local tensor, GPU-launch, parity, image or final-selection approval.',
    'public_score': proposal['public_score'], 'public_sha256': proposal['sha256'],
    'timeouts50': proposal['timeouts50'], 't4_slow': proposal['t4_slow'],
    'proposal_snapshot': str((out / 'LB2A.snapshot.json').relative_to(root)),
    'proposal_sha256': sha(out / 'LB2A.snapshot.json'), 'intent_sha256': sha(out / 'intent.json'),
    'binding_receipt_sha256': sha(binding_path), 'score_receipt_sha256': sha(score_check_path),
    'score_record_sha256': sha(score_path), 'export_plan_checker_sha256': sha(plan_review_path),
    'spec_sha256': sha(folder / 'source/package/spec.json') if (folder / 'source/package/spec.json').exists() else None,
    'export_status_at_proposal': proposal['export_status'], 'export_job': proposal['export_job'],
    'B_files_written': False, 'final_llm_selected': False, 'image_approved': False,
}
target.write_text(json.dumps(record, indent=2) + '\n')
print(json.dumps({'receipt': str(target.relative_to(root)), 'verdict': 'GO', 'scope': record['scope']}))
