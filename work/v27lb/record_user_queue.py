"""Record the user's five queued files and exactly two additional Sunday slots."""
import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[4]
BUS = ROOT / 'outputs/handoff/v22'
REPORT = ROOT / 'outputs/public/v27lb-user-queue-20261115-2255.json'
FILES = {
    '01': 'v27.9-nop-ngay/01-g1d-final.jsonl',
    '02': 'v27.9-nop-ngay/02-g1d-c1440.jsonl',
    '03': 'v27.9-nop-ngay/03-soup-g1a-g1b.jsonl',
    '09': 'v27.9-nop-tiep/09-g1g-first.jsonl',
    '10': 'v27.9-nop-tiep/10-soup-g1d-first-final.jsonl',
}
QUOTE = 'tức là hôm nay còn 2 file để nộp nữa đó, 1 2 3 9 10 đang trong hàng chờ nộp rồi'
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main(check=False):
    stamp = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
    budget = BUS / 'PUBLIC-BUDGET.md'
    text = budget.read_text()
    rows = [{'number': number, 'file': 'outputs/public/' + name,
             'sha256': sha(ROOT / 'outputs/public' / name),
             'status': 'USER_QUEUED_FOR_SUBMISSION', 'submission_confirmed': False,
             'public_score': None} for number, name in FILES.items()]
    if check:
        receipt = json.loads(REPORT.read_text())
        assert receipt['user_message_verbatim'] == QUOTE and receipt['files'] == rows
        assert receipt['additional_sunday_slots'] == 2 and receipt['monday_slots'] == 20
        assert text.startswith('Sun left 2 / 12 | Mon left 20 / 20\n')
        for row in rows:
            line = next(line for line in text.splitlines() if '| ' + row['file'] + ' |' in line)
            assert row['sha256'] in line and 'User queued; reserved' in line
        now = (BUS / 'V27B-NOW.md').read_text()
        assert 'Sun2/12 additional slots' in now and '01/02/03/09/10' in now
        assert '57.65' in now
        target = BUS / 'C/v27C-v27lb-user-queue-2255.json'
        assert not target.exists()
        target.write_text(json.dumps({'time': stamp, 'verdict': 'GO', 'scope': 'User queue accounting; no portal submission or score inferred',
            'source_receipt': str(REPORT.relative_to(ROOT)), 'source_sha256': sha(REPORT),
            'rehashed_files': rows, 'additional_sunday_slots': 2, 'monday_slots': 20}, indent=2) + '\n')
        print(json.dumps({'verdict': 'GO', 'queued': list(FILES), 'additional_slots': 2}))
        return
    assert not REPORT.exists(), 'Preserve this one-shot user report'
    assert text.startswith('Sun left 8 / 12 | Mon left 20 / 20\n')
    for row in rows:
        line = next(line for line in text.splitlines() if '| ' + row['file'] + ' |' in line)
        assert row['sha256'] in line and line.endswith('Awaiting user report; not charged |')
        text = text.replace(line, line.replace('Awaiting user report; not charged',
            'User queued; reserved; submission timestamp and score unconfirmed'))
    text = text.replace('Sun left 8 / 12 | Mon left 20 / 20', 'Sun left 2 / 12 | Mon left 20 / 20', 1)
    text += (f'\n[V27B] {stamp}: latest user correction supersedes the earlier8-slot balance: '
             'two additional Sunday files remain beyond the user queue01/02/03/09/10. '
             'The header now means unallocated availability after those five reservations. '
             'No portal submission timestamp or new score is inferred. Monday20 unchanged.\n')
    REPORT.write_text(json.dumps({'time': stamp, 'user_message_verbatim': QUOTE,
        'additional_sunday_slots': 2, 'monday_slots': 20, 'files': rows,
        'supersedes': 'Earlier Sunday8 balance; latest explicit user correction controls',
        'portal_accessed': False, 'new_score_reported': False}, indent=2) + '\n')
    budget.write_text(text)
    with (BUS / 'PUBLIC.md').open('a') as stream:
        stream.write(f'\n\n## [V27B] User submission queue {stamp}\n'
            'Files01/02/03/09/10 are user-queued for submission; reserve them and prepare only two additional Sunday files. '
            'No new public score or portal submission timestamp was supplied. '
            f'Exact file hashes: `{REPORT.relative_to(ROOT)}`. Monday20 unchanged.\n')
    now_path = BUS / 'V27B-NOW.md'
    lines = now_path.read_text().splitlines()
    lines[0] = stamp + ' v27.9 lane B ACTIVE'
    for i, line in enumerate(lines):
        if line.startswith('Sun8/12'):
            lines[i] = ('Sun2/12 additional slots (latest user correction), Mon20/20. '
                '01/02/03/09/10 user-queued/reserved, no scores yet. Five scored files06/04/05/08/07 unchanged. '
                'Prepare last two in P order for23:15–23:45.')
    now_path.write_text('\n'.join(lines) + '\n')
    print(json.dumps({'queued': list(FILES), 'additional_slots': 2, 'new_scores': 0}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    main(parser.parse_args().check)
