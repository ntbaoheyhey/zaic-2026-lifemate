"""Record the user's corrected 06/04/05/08/07 screenshot batch exactly once."""
import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).parent
BUS = ROOT / 'outputs/handoff/v22'
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
stamp = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
rows = [
    ('06-g1a-final', 'v26a-g1a-final-public-01', 55.83, '22:25:12'),
    ('04-soup-g1a-g1c', 'v26a-soup-g1a-g1c-public-02', 56.68, '22:25:41'),
    ('05-g1c-final', 'v26a-g1c-final-public-01', 56.01, '22:26:10'),
    ('08-g1f-final', 'v26a-g1f-final-public-01', 56.65, '22:26:28'),
    ('07-g1b-final', 'v26a-g1b-final-public-01', 55.52, '22:27:15'),
]
batch = HERE / 'score-batch-20261115-2231'
assert not batch.exists(), 'Preserve the recorded batch; corrections require a new explicit receipt'
prepared = []
best = ROOT / 'work/v27/public/v26a-g1d-first-public-01/public.jsonl'
best_rows = {r['id']: r for r in map(json.loads, best.read_text().splitlines())}
assert len(best_rows) == 634
for name, job, value, portal_time in rows:
    file = ROOT / 'outputs/public/v27.9-nop-ngay' / (name + '.jsonl')
    receipt = ROOT / 'outputs/public' / (job + '.score.json')
    assert not receipt.exists(), 'Do not replace an earlier score without a correction workflow'
    review_path = BUS / 'C' / ('v27C-' + job + '-delivery-v277.json')
    review = load(review_path)
    assert review['verdict'] == 'GO' and sha(file) == review['sha256'] == sha(ROOT / review['file'])
    assert review['kit_validation']['samples'] == 634 and review['kit_validation']['kit_validation_exit'] == 0
    assert review['collection_sha256'] == sha(ROOT / 'outputs/kaggle' / job / 'collected/collection.json')
    assert review['plan_sha256'] == sha(ROOT / 'outputs/kaggle' / job / 'launch/plan.local.json')
    predictions = {r['id']: r for r in map(json.loads, file.read_text().splitlines())}
    assert predictions.keys() == best_rows.keys()
    same = sum(predictions[k]['state_hash'] == best_rows[k]['state_hash'] for k in predictions)
    counts = review['counters']
    record = {'session': 'V27LB', 'time': stamp, 'metric': 'public', 'public_score': value, 'value': value,
              'source': 'user_report: portal screenshot plus corrected chronological file order 06,04,05,08,07',
              'submitted_at': '2026-11-15T' + portal_time + '+07:00', 'job': job,
              'file': str(file.relative_to(ROOT)), 'sha256': sha(file),
              'checker': str(review_path.relative_to(ROOT)), 'checker_sha256': sha(review_path),
              'controller_commit': review['source_commit'], 'spec': review['spec'],
              'checkpoint': review['checkpoint'], 'collection_sha256': review['collection_sha256'],
              'timeouts_at_50s': counts['timeouts_at_50s'],
              'T4_samples_over_27_5s': counts['samples_over_27_5s_on_t4'],
              'a152_delta': review['A152']['delta'], 'init_line': 'F4-init',
              'identity_to_g1d_first_pct': same * 100 / 634, 'identity_samples': 634,
              'timing_eligible': counts['timeouts_at_50s'] <= 1 and counts['samples_over_27_5s_on_t4'] <= 70,
              'budget': 'v27.9 Sunday; user confirms8 remaining after this batch',
              'portal_independently_verified': False, 'assistant_portal_upload_performed': False,
              'used_for_training': False, 'used_for_per_sample_tuning': False,
              'final_selection': False, 'corrected_order': True}
    prepared.append((receipt, record))
budget_path = BUS / 'PUBLIC-BUDGET.md'
budget = budget_path.read_text()
for _, record in prepared:
    assert sum(record['sha256'] in line for line in budget.splitlines()) == 1
assert budget.splitlines()[0] == 'Sun left 12 / 12 | Mon left 20 / 20'
batch.mkdir()
image_paths = [
    '/var/folders/lc/mz_cryms1dx3rc8w3gy5ksfw0000gp/T/codex-clipboard-86494c51-49d5-4dc0-bcd4-1ca81015f880.png',
    '/var/folders/lc/mz_cryms1dx3rc8w3gy5ksfw0000gp/T/codex-clipboard-4c5a91f5-002e-4e29-986f-16079382195a.png',
]
evidence = []
for index, original in enumerate(image_paths):
    dest = batch / f'user-evidence-{index + 1}.png'
    shutil.copyfile(original, dest)
    evidence.append({'file': str(dest.relative_to(ROOT)), 'sha256': sha(dest)})
batch_record = {'time': stamp, 'rows': [r for _, r in prepared], 'evidence': evidence,
                'user_corrected_order': [6, 4, 5, 8, 7], 'superseded_order': [8, 7, 6, 5, 4],
                'sunday_remaining_user_confirmed': 8, 'monday_remaining': 20,
                'balance_reconciliation': 'User explicitly corrected remaining balance to8; +1 relative to12 minus5. No extra score inferred.',
                'highest_batch_score': 56.68, 'best_remains': 57.65, 'LB2A_change': False}
(batch / 'user-report.json').write_text(json.dumps(batch_record, indent=2) + '\n')
for receipt, record in prepared:
    record['user_report_copy'] = str((batch / 'user-report.json').relative_to(ROOT))
    record['user_report_sha256'] = sha(batch / 'user-report.json')
    receipt.write_text(json.dumps(record, indent=2) + '\n')
lines = budget.splitlines()
lines[0] = 'Sun left 8 / 12 | Mon left 20 / 20'
for _, record in prepared:
    index = next(i for i, line in enumerate(lines) if record['sha256'] in line)
    fields = lines[index].split('|')
    fields[-2] = f" {record['public_score']:.2f}; submitted {record['submitted_at']}; user-corrected order "
    lines[index] = '|'.join(fields)
lines += ['', (f"[V27B] {stamp}: user confirms8 Sunday slots remaining after the five reports. "
          'Use this explicit balance; it supersedes arithmetic7 (adjustment+1). Monday20 unchanged.')]
budget_path.write_text('\n'.join(lines) + '\n')
with (BUS / 'PUBLIC.md').open('a') as stream:
    stream.write(f'\n\n## [V27B] Corrected user score batch {stamp}\n'
                 'User corrected chronological order to06→04→05→08→07. Prior verbal mapping08→07→06→05→04 is void.\n\n'
                 '| File | Job | Submitted VN | SHA256 | Public | Delta vs57.65 | Timeouts50 | T4>27.5 | A152 delta |\n'
                 '|---|---|---|---|---:|---:|---:|---:|---:|\n')
    for _, r in prepared:
        stream.write(f"| {Path(r['file']).name} | [V27B] {r['job']} | {r['submitted_at']} | {r['sha256']} | "
                     f"{r['public_score']:.2f} | {r['public_score'] - 57.65:+.2f} | {r['timeouts_at_50s']} | "
                     f"{r['T4_samples_over_27_5s']} | {r['a152_delta']} |\n")
    stream.write('User-authoritative balance: Sun8/12, Mon20/20. No file meets58.15; BEST57.65 remains; LB2A unchanged.\n')
now_path = BUS / 'V27B-NOW.md'
now = now_path.read_text().splitlines()
now[0] = stamp + ' v27.9 lane B ACTIVE'
for index, line in enumerate(now):
    if line.startswith('Sun'):
        now[index] = 'Sun8/12 (user-corrected balance), Mon20/20. Five reviewer files scored in corrected order06/04/05/08/07; 01–03 and09 unreported.'
    if line.startswith('B1 learning'):
        now[index] = 'B1: five new scores recorded; best batch56.68 soup(a,c)<BEST57.65; no LB2A proposal. Corrected order supersedes first message. New leader -> immediate LB2A/export within30min.'
header = next(i for i, line in enumerate(now) if line.startswith('| Scored job |'))
end = next(i for i in range(header + 2, len(now)) if not now[i].startswith('|'))
leaderboard = now[header + 2:end]
for _, r in prepared:
    leaderboard.append(f"| {r['job']} | {r['public_score']:.2f} | {r['public_score'] - 57.65:+.2f} | "
                       f"{r['identity_to_g1d_first_pct']:.4f}% | {r['timeouts_at_50s']} | "
                       f"{r['T4_samples_over_27_5s']} | {r['a152_delta']} | F4-init | "
                       f"{'yes' if r['timing_eligible'] else 'no'} |")
leaderboard.sort(key=lambda line: -float(line.split('|')[2].strip()))
now[header + 2:end] = leaderboard
now_path.write_text('\n'.join(now) + '\n')
print(json.dumps({'recorded': [{k: r[k] for k in ('job', 'public_score', 'submitted_at')} for _, r in prepared],
                  'Sun_left': 8, 'Mon_left': 20, 'best': 57.65, 'LB2A_changed': False}))
