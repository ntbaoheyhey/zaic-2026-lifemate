"""Independently check the corrected user batch against immutable file bindings."""
import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[4]
BUS = ROOT / 'outputs/handoff/v22'
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
expected = {
    'v26a-g1a-final-public-01': ('06-g1a-final.jsonl', 55.83, '22:25:12'),
    'v26a-soup-g1a-g1c-public-02': ('04-soup-g1a-g1c.jsonl', 56.68, '22:25:41'),
    'v26a-g1c-final-public-01': ('05-g1c-final.jsonl', 56.01, '22:26:10'),
    'v26a-g1f-final-public-01': ('08-g1f-final.jsonl', 56.65, '22:26:28'),
    'v26a-g1b-final-public-01': ('07-g1b-final.jsonl', 55.52, '22:27:15'),
}
budget = (BUS / 'PUBLIC-BUDGET.md').read_text()
assert budget.splitlines()[0] == 'Sun left 8 / 12 | Mon left 20 / 20'
now = (BUS / 'V27B-NOW.md').read_text()
public = (BUS / 'PUBLIC.md').read_text()
records = []
for job, (filename, value, submitted) in expected.items():
    path = ROOT / 'outputs/public' / (job + '.score.json')
    row = load(path)
    file = ROOT / 'outputs/public/v27.9-nop-ngay' / filename
    review = load(ROOT / row['checker'])
    assert row['job'] == job and row['public_score'] == row['value'] == value
    assert row['submitted_at'] == f'2026-11-15T{submitted}+07:00'
    assert row['file'] == str(file.relative_to(ROOT))
    assert sha(file) == row['sha256'] == review['sha256']
    assert sha(ROOT / row['checker']) == row['checker_sha256'] and review['verdict'] == 'GO'
    assert row['spec'] == review['spec'] and row['checkpoint'] == review['checkpoint']
    assert row['timeouts_at_50s'] == review['counters']['timeouts_at_50s']
    assert row['T4_samples_over_27_5s'] == review['counters']['samples_over_27_5s_on_t4']
    assert row['a152_delta'] == review['A152']['delta']
    assert f'| {job} | {value:.2f} |' in now
    assert any(filename in line and f'{value:.2f}; submitted' in line for line in budget.splitlines())
    assert any(filename in line and f'| {value:.2f} |' in line for line in public.splitlines())
    assert sha(ROOT / row['user_report_copy']) == row['user_report_sha256']
    report = load(ROOT / row['user_report_copy'])
    assert report['user_corrected_order'] == [6, 4, 5, 8, 7]
    for evidence in report['evidence']:
        assert sha(ROOT / evidence['file']) == evidence['sha256']
    records.append({'job': job, 'score': value, 'sha256': row['sha256'], 'score_receipt_sha256': sha(path)})
assert max(r['score'] for r in records) < 57.65
target = BUS / 'C/v27C-v27lb-corrected-scores-2231.json'
assert not target.exists()
result = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'verdict': 'GO',
          'scope': 'Corrected user-report mapping and local immutable bindings; no independent portal access.',
          'records': records, 'Sunday_remaining_user_confirmed': 8, 'Monday_remaining': 20,
          'prior_mapping_superseded': True, 'best_remains': 57.65, 'candidate_swap': False}
target.write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps({'verdict': 'GO', 'scores_checked': len(records), 'Sun_left': 8, 'Mon_left': 20}))
