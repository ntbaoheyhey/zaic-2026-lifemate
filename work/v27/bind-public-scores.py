"""Attach exact measurement bindings to the three reviewer-recorded scores."""
import hashlib
import json
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
jobs = ['v26a-g1d-first-public-01', 'v26a-g1a-mid-public-01', 'v26d-f4-public-token-recovery-01']
dest = root / 'work/v27/score-bindings'
dest.mkdir(exist_ok=True)
rows = []
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
for job in jobs:
    suffix = '-public.score.json' if job.startswith('v26d') else '.score.json'
    score_path = root / 'outputs/public' / (job + suffix)
    reported = json.loads(score_path.read_text())
    review_path = root / 'outputs/handoff/v22/C' / ('v27C-' + job + '-delivery-v273.json')
    review = json.loads(review_path.read_text())
    assert review['status'] == 'GO'
    assert reported['sha256'] == review['sha256'] == sha(root / reported['file'])
    raw_copy = dest / (job + '-user-report.json')
    assert not raw_copy.exists()
    raw_copy.write_bytes(score_path.read_bytes())
    plan = json.loads((root / 'outputs/kaggle' / job / 'launch/plan.local.json').read_text())
    row = {**reported, 'controller_commit': review['source_commit'],
           'source_sha256': review['source_sha256'], 'spec': review['spec'],
           'checkpoint': plan.get('g1_checkpoint'),
           'collection_sha256': review['collection_sha256'],
           'checker': str(review_path.relative_to(root)), 'checker_sha256': sha(review_path),
           'user_report_copy': str(raw_copy.relative_to(root)), 'user_report_sha256': sha(raw_copy),
           'score_receipt': str(score_path.relative_to(root)),
           'timeouts_at_50s': review['counters']['timeouts_at_50s'],
           'T4_samples_over_27_5s': review['counters']['samples_over_27_5s_on_t4'],
           'alpha': 1.0, 'asr': 'W-PL all5036 e4', 'public_watchdog': 50,
           'used_for_training': False, 'used_for_per_sample_tuning': False,
           'assistant_portal_upload_performed': False, 'final_selection': False}
    rows.append(row)
out = dest / 'draft.json'
assert not out.exists()
out.write_text(json.dumps({'time': datetime.now().astimezone().isoformat(), 'rows': rows}, indent=2) + '\n')
print(json.dumps({'status': 'DRAFT_AWAIT_SEPARATE_RAW_CHECK', 'jobs': jobs}))
