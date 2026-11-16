"""Hand exactly the two reserved Sunday files together after their raw checkers."""
import argparse
import json
import shutil
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from measure_public import HERE, ROOT, load, raw, sha
from public_policy import delivery_reasons

BUS = ROOT / 'outputs/handoff/v22'
OUT = ROOT / 'outputs/public/v27.9-nop-tiep'
ITEMS = [
    ('v26d-f5-public-recovery-date-v27-01', '11-f5-recovery-date.jsonl', 'measure_f5_information.py',
     'Exact F5 parent under the same recovery/date flags; measures what G1 training added.'),
    ('v26a-g1c-first-public-01', '12-g1c-first.jsonl', 'measure_public.py',
     'Early G1c checkpoint versus the scored G1c-final56.01 trajectory; information file.'),
]
BATCH = 'v27lb-sunday-last-two'


def require_time(stamp, last):
    start = datetime.fromisoformat('2026-11-15T23:15:00+07:00')
    end = datetime.fromisoformat('2026-11-15T23:45:00+07:00')
    if not start <= stamp <= end:
        raise ValueError('The reserved Sunday batch is handed only23:15–23:45')
    if last and stamp - last < timedelta(minutes=20):
        raise ValueError('Keep20minutes between handoff messages')


def verify_inputs():
    inventory = raw.all_scored()
    rows = []
    for job, filename, source_name, reason in ITEMS:
        checker = BUS / 'C' / f'v27C-{job}-delivery-v279-r01.json'
        review = load(checker)
        assert review['job'] == job and review['verdict'] == review['delivery_verdict'] == 'GO'
        assert review['separate_checker'] is True and review['producer_metrics_read'] is False
        assert review['delivery_policy'] == 'v27.9 section P'
        assert review['kit_validation']['samples'] == 634 and review['kit_validation']['kit_validation_exit'] == 0
        assert review['measurement_source_sha256'] == sha(HERE / source_name)
        assert review['policy_source_sha256'] == sha(HERE / 'public_policy.py')
        source = HERE / 'public' / job / 'r01/producer/public.jsonl'
        assert str(source.relative_to(ROOT)) == review['file'] and sha(source) == review['sha256']
        directory = ROOT / 'outputs/kaggle' / job
        assert sha(directory / 'launch/plan.local.json') == review['plan_sha256']
        assert sha(directory / 'collected/collection.json') == review['collection_sha256']
        predictions = raw.read_rows([source])
        identities = []
        for other in inventory:
            compared = raw.read_rows([ROOT / other['file']])
            assert set(predictions) == set(compared) and len(compared) == 634
            identical = sum(predictions[key]['state_hash'] == compared[key]['state_hash'] for key in compared)
            identities.append({**other, 'samples': 634, 'identical_final_states': identical,
                               'identity_pct': identical * 100 / 634})
        assert not delivery_reasons(review['A152'], identities)
        rows.append({'job': job, 'filename': filename, 'file': str((OUT / filename).relative_to(ROOT)),
            'source': str(source.relative_to(ROOT)), 'sha256': review['sha256'],
            'checker': str(checker.relative_to(ROOT)), 'checker_sha256': sha(checker),
            'A152': review['A152'], 'timeouts50': review['counters']['timeouts_at_50s'],
            't4_slow': review['counters']['samples_over_27_5s_on_t4'], 'reason': reason,
            'scored_identity_comparisons_at_handoff': identities,
            'submitted': False, 'public_score': None, 'slot_charged': False, 'batch': BATCH})
    return rows


def main(mode):
    stamp = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
    rows = verify_inputs()
    budget = BUS / 'PUBLIC-BUDGET.md'
    text = budget.read_text()
    assert text.startswith('Sun left 2 / 12 | Mon left 20 / 20\n')
    queued = load(ROOT / 'outputs/public/v27lb-user-queue-20261115-2255.json')
    assert queued['additional_sunday_slots'] == 2
    if mode == 'verify':
        for row in rows:
            assert sha(ROOT / row['file']) == row['sha256']
            receipt = load(OUT / row['filename'].replace('.jsonl', '.handoff.json'))
            assert all(receipt[key] == row[key] for key in ('job', 'file', 'sha256', 'checker_sha256', 'batch'))
            assert row['sha256'] in text and not receipt['submitted'] and not receipt['slot_charged']
        path = BUS / 'C/v27C-v27lb-last-two-handoff.json'
        assert not path.exists()
        raw.atomic_json(path, {'time': stamp.isoformat(), 'verdict': 'GO', 'batch': BATCH,
            'rehashed_files': [{key: row[key] for key in ('file', 'sha256', 'checker', 'checker_sha256')} for row in rows],
            'source_sha256': sha(__file__), 'portal_submission': False, 'new_scores': False})
        print(json.dumps({'verdict': 'GO', 'batch': BATCH, 'files': [row['file'] for row in rows]}))
        return
    assert all(row['sha256'] not in text for row in rows), 'Do not re-hand an existing file'
    assert all(not (OUT / row['filename']).exists() for row in rows)
    assert all(not (OUT / row['filename'].replace('.jsonl', '.handoff.json')).exists() for row in rows)
    if mode == 'dry-run':
        raw.atomic_json(HERE / 'last-two-dry-run.json', {'time': stamp.isoformat(), 'ready': True,
            'delivery_not_before': '2026-11-15T23:15:00+07:00', 'rows': rows})
        print(json.dumps({'ready': True, 'count': 2, 'delivery_not_before': '23:15',
                          'sha256': [row['sha256'] for row in rows]}))
        return
    past = [datetime.fromisoformat(load(path)['time']) for path in OUT.glob('*.handoff.json')]
    require_time(stamp, max(past) if past else None)
    attempt = HERE / 'last-two-handoff-attempt.json'
    assert not attempt.exists(), 'Reconcile any earlier partial handoff; never duplicate'
    raw.atomic_json(attempt, {'time': stamp.isoformat(), 'rows': rows, 'budget_before_sha256': sha(budget)})
    budget_rows = []
    for row in rows:
        shutil.copyfile(ROOT / row['source'], ROOT / row['file'])
        assert sha(ROOT / row['file']) == row['sha256']
        row['time'] = stamp.isoformat()
        raw.atomic_json(OUT / row['filename'].replace('.jsonl', '.handoff.json'), row)
        budget_rows.append(f"| {stamp.isoformat()} | {row['file']} | {row['sha256']} | {row['reason']} | Handed; awaiting user queue/submission/score report |")
    marker = '\nEarlier scores retained for provenance (before the reset):'
    assert text.count(marker) == 1
    before, after = text.split(marker)
    budget.write_text(before.rstrip() + '\n' + '\n'.join(budget_rows) + '\n' + marker + after)
    with (BUS / 'PUBLIC.md').open('a') as stream:
        stream.write(f'\n\n## [V27B] Last two Sunday handoffs {stamp.isoformat()}\n'
            '| File | Job | SHA256 | A152 basis | Timeout50 | T4slow | Checker | Score |\n'
            '|---|---|---|---|---:|---:|---|---|\n')
        for row in rows:
            stream.write(f"| {row['file']} | {row['job']} | {row['sha256']} | {row['A152']['basis']} | {row['timeouts50']} | {row['t4_slow']} | GO {row['checker']} | Unreported |\n")
    with (OUT / 'README.md').open('a') as stream:
        for row in rows:
            stream.write(f"- {row['filename']}: SHA256 `{row['sha256']}`. {row['reason']} Checker `{row['checker']}`.\n")
    now_path = BUS / 'V27B-NOW.md'
    lines = now_path.read_text().splitlines()
    lines[0] = stamp.isoformat() + ' v27.9 lane B ACTIVE'
    for i, line in enumerate(lines):
        if line.startswith('P last two '):
            lines[i] = 'P last two HANDED together:11 F5 recovery/date parent,12 G1c-first; both634/0timeouts/current identity<98. No additional Sunday handoff unless user changes the allowance. Scores/submissions pending.'
    now_path.write_text('\n'.join(lines) + '\n')
    print(json.dumps({'time': stamp.isoformat(), 'batch': BATCH, 'files': [row['file'] for row in rows], 'charged': False}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['dry-run', 'execute', 'verify'])
    main(parser.parse_args().mode)
