"""Stage, independently check and hand exact Monday B candidates without debits."""
import argparse
import fcntl
import json
import re
import shutil
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from measure_public import HERE, ROOT, load, raw, sha
from public_policy import delivery_reasons

BUS = ROOT / 'outputs/handoff/v22'
OUT = ROOT / 'outputs/public/v27.9-mon'
ITEMS = {
    'v27lb-soup-g1d-first-c1440-public-01': (
        '13-soup-g1d-first-c1440.jsonl', 'measurement_results.py', '',
        'Uniform soup of the checked G1d first and c1440 checkpoints.'),
    'v27lb-soup-g1d-first-g1g-first-public-01': (
        '14-soup-g1d-first-g1g-first.jsonl', 'pilot_pair_results.py', 'attempt02',
        'Uniform same-initializer soup of the G1d and G1g pilot checkpoints.'),
    'v27lb-g1d-c720-public-01': (
        '15-g1d-c720.jsonl', 'pilot_pair_results.py', 'attempt02',
        'Retained G1d c720 from the complete finite training trajectory.'),
    'v27lb-g1g-final-public-01': (
        '16-g1g-final.jsonl', 'pilot_pair_results.py', 'attempt02',
        'G1g final, only if its complete final checkpoint and measurements pass.'),
    'v27lb-g1d-c1080-public-01': (
        '17-g1d-c1080.jsonl', 'pilot_pair_results.py', 'attempt02',
        'Retained G1d c1080 from the complete finite training trajectory.'),
}


def require_time(stamp, last):
    if stamp.tzinfo is None:
        raise ValueError('Require an explicit timezone')
    start = datetime.fromisoformat('2026-11-16T00:00:00+07:00')
    end = datetime.fromisoformat('2026-11-16T17:30:00+07:00')
    if not start <= stamp <= end:
        raise ValueError('Monday candidates must be handed before the17:30 score cutoff')
    if last is not None and stamp - last < timedelta(minutes=20):
        raise ValueError('Keep20minutes between delivery messages')


def select_jobs(jobs):
    if not 1 <= len(jobs) <= 4 or len(set(jobs)) != len(jobs) or set(jobs) - ITEMS.keys():
        raise ValueError('Require1-4 distinct allowlisted jobs')
    return jobs


def require_budget(text, pending, handed, count):
    match = re.fullmatch(r'Sun left 0 / 12 \| Mon left (\d+) / 20', text.splitlines()[0])
    if not match or not 0 <= int(match[1]) <= 20:
        raise ValueError('Require the current checked Monday budget')
    if int(match[1]) - pending - count < 6 or handed + count > 14:
        raise ValueError('Preserve4 user-choice and2 parity slots; at most14 candidates')


def checked_review(job, review, source_name):
    assert review['job'] == job
    assert review['verdict'] == review['delivery_verdict'] == 'GO'
    assert review['separate_checker'] is True and review['producer_metrics_read'] is False
    assert review['delivery_policy'] == 'v27.9 section P'
    assert review['kit_validation']['samples'] == 634
    assert review['kit_validation']['kit_validation_exit'] == 0
    assert review['measurement_source_sha256'] == sha(HERE / source_name)
    assert review['policy_source_sha256'] == sha(HERE / 'public_policy.py')
    assert review['source_commit'] == '453ae9f1f3cafd4485cefbbfa2f75db458786f77'
    assert review['spec']['alpha'] == 1
    flags = review['spec']['controller']
    assert flags['recover_empty_search'] is True and flags['date_table'] is True
    assert flags['untranslated_fallback'] is False and flags['max_recovery_calls'] == 3


def verify_inputs(jobs, attempt):
    select_jobs(jobs)
    assert type(attempt) is int and attempt >= 1
    inventory = raw.all_scored()
    rows = []
    for job in jobs:
        filename, source_name, storage, reason = ITEMS[job]
        path = BUS / 'C' / f'v27C-{job}-delivery-v279-r{attempt:02d}.json'
        review = load(path)
        checked_review(job, review, source_name)
        stage = HERE / 'results' / job / f'r{attempt:02d}'
        source = stage / 'producer/public.jsonl'
        assert str(source.relative_to(ROOT)) == review['file'] and sha(source) == review['sha256']
        assert (stage / 'checker/public.jsonl').read_bytes() == source.read_bytes()
        launch = HERE / 'evidence-view/outputs/kaggle' / job / 'launch'
        col = HERE / 'measurements' / job / storage / 'collected'
        assert sha(launch / 'plan.local.json') == review['plan_sha256']
        assert sha(col / 'collection.json') == review['collection_sha256']
        collection = load(col / 'collection.json')
        assert collection['job'] == job and collection['remote_status'] == 'COMPLETE'
        assert load(launch / 'plan.local.json')['g1_checkpoint'] == review['checkpoint']
        for name, pin in collection['files_sha256'].items():
            evidence = (col / name).resolve()
            assert evidence.is_relative_to(col.resolve()) and sha(evidence) == pin
        predictions = raw.read_rows([source])
        assert len(predictions) == 634
        identities = []
        for other in inventory:
            compared = raw.read_rows([ROOT / other['file']])
            assert len(compared) == 634 and set(predictions) == set(compared)
            same = sum(predictions[key]['state_hash'] == compared[key]['state_hash'] for key in compared)
            identities.append({**other, 'samples': 634, 'identical_final_states': same,
                               'identity_pct': same * 100 / 634})
        assert not delivery_reasons(review['A152'], identities)
        counts = review['counters']
        rows.append({'job': job, 'file': str((OUT / filename).relative_to(ROOT)),
                     'filename': filename, 'source': str(source.relative_to(ROOT)),
                     'sha256': sha(source), 'checker': str(path.relative_to(ROOT)),
                     'checker_sha256': sha(path), 'A152': review['A152'],
                     'timeouts50': counts['timeouts_at_50s'],
                     't4_slow': counts['samples_over_27_5s_on_t4'],
                     'counters': counts, 'reason': reason,
                     'scored_identity_comparisons_at_handoff': identities})
    return rows


def handoffs():
    return [load(path) for path in (ROOT / 'outputs/public').glob('v27.9-*/*.handoff.json')]


def check_capacity(rows, stamp):
    prior = handoffs()
    last = max((datetime.fromisoformat(row['time']) for row in prior), default=None)
    require_time(stamp, last)
    monday = [row for row in prior if row.get('budget_day') == '2026-11-16']
    pending = 0
    for row in monday:
        score = ROOT / 'outputs/public' / (row['job'] + '.score.json')
        # Only explicit user-report records establish a consumed reservation.
        if not score.exists():
            pending += 1
    text = (BUS / 'PUBLIC-BUDGET.md').read_text()
    require_budget(text, pending, len(monday), len(rows))
    assert len({row['sha256'] for row in rows}) == len(rows)
    for row in rows:
        assert row['sha256'] not in text, 'Never hand identical bytes twice'
        assert not (ROOT / row['file']).exists()
        assert not (OUT / row['filename'].replace('.jsonl', '.handoff.json')).exists()
    return text


def main(mode, batch, jobs, attempt):
    assert re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', batch)
    select_jobs(jobs)
    stamp = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
    rows = verify_inputs(jobs, attempt)
    work = HERE / 'monday-handoffs' / batch
    preview = work / 'preview.json'
    checked = BUS / 'C' / f'v27C-v27lb-monday-{batch}-ready.json'
    source_pin = sha(__file__)
    if mode == 'verify':
        ready = load(checked)
        assert ready['verdict'] == 'GO' and ready['rows'] == rows
        receipt = load(work / 'delivered.json')
        assert receipt['rows'] == rows and receipt['slot_charged'] is False
        for row in rows:
            assert sha(ROOT / row['file']) == row['sha256']
            delivered = load(OUT / row['filename'].replace('.jsonl', '.handoff.json'))
            assert all(delivered[key] == value for key, value in row.items())
            assert delivered['batch'] == batch and delivered['slot_charged'] is False
            assert delivered['sha256'] in (BUS / 'PUBLIC-BUDGET.md').read_text()
        target = BUS / 'C' / f'v27C-v27lb-monday-{batch}-handoff.json'
        assert not target.exists()
        raw.atomic_json(target, {'time': stamp.isoformat(), 'verdict': 'GO', 'rows': rows,
                                'source_sha256': source_pin, 'slot_charged': False})
        print(json.dumps({'verdict': 'GO', 'files': [row['file'] for row in rows]}))
        return
    budget_before = check_capacity(rows, stamp)
    work.mkdir(parents=True, exist_ok=True)
    report = {'rows': rows, 'jobs': jobs, 'attempt': attempt, 'source_sha256': source_pin}
    if mode == 'preview':
        assert not preview.exists(), 'Preserve earlier previews'
        raw.atomic_json(preview, {'time': stamp.isoformat(), **report, 'verdict': 'AWAIT_CHECKER'})
        print(json.dumps({'ready_for_separate_check': True, 'jobs': jobs, 'handed': False}))
        return
    produced = load(preview)
    assert all(produced[key] == value for key, value in report.items())
    if mode == 'check':
        assert not checked.exists()
        raw.atomic_json(checked, {'time': stamp.isoformat(), **report, 'verdict': 'GO',
                                 'preview_sha256': sha(preview), 'independent_rehash': True})
        print(json.dumps({'verdict': 'GO', 'handed': False, 'jobs': jobs}))
        return
    ready = load(checked)
    assert ready['verdict'] == 'GO' and ready['preview_sha256'] == sha(preview)
    assert all(ready[key] == value for key, value in report.items())
    marker = '\nEarlier scores retained for provenance (before the reset):'
    assert budget_before.count(marker) == 1
    guard = work / 'delivery-attempt.json'
    assert not guard.exists(), 'Reconcile partial delivery; never duplicate it'
    raw.atomic_json(guard, {'time': stamp.isoformat(), **report,
                           'budget_before_sha256': sha(BUS / 'PUBLIC-BUDGET.md')})
    OUT.mkdir(exist_ok=True)
    for row in rows:
        shutil.copyfile(ROOT / row['source'], ROOT / row['file'])
        assert sha(ROOT / row['file']) == row['sha256']
        raw.atomic_json(OUT / row['filename'].replace('.jsonl', '.handoff.json'),
                        {**row, 'time': stamp.isoformat(), 'batch': batch,
                         'budget_day': '2026-11-16', 'submitted': False,
                         'public_score': None, 'slot_charged': False})
    before, after = budget_before.split(marker)
    additions = [f"| {stamp.isoformat()} | {r['file']} | {r['sha256']} | {r['reason']} | Handed; awaiting user report; not charged |" for r in rows]
    (BUS / 'PUBLIC-BUDGET.md').write_text(before.rstrip() + '\n' + '\n'.join(additions) + '\n' + marker + after)
    with (BUS / 'PUBLIC.md').open('a') as stream:
        stream.write(f'\n\n## [V27B] Monday checked handoff {stamp.isoformat()}\n'
                     '| Job | File | SHA256 | A152 delta | Timeout50 | T4slow | Score |\n'
                     '|---|---|---|---:|---:|---:|---|\n')
        for row in rows:
            stream.write(f"| [V27B] {row['job']} | {row['file']} | {row['sha256']} | {row['A152']['delta']} | {row['timeouts50']} | {row['t4_slow']} | Unreported; not charged |\n")
    with (OUT / 'README.md').open('a') as stream:
        for row in rows:
            stream.write(f"- {row['filename']}: SHA256 `{row['sha256']}`. {row['reason']} Checker `{row['checker']}`.\n")
    raw.atomic_json(work / 'delivered.json', {'time': stamp.isoformat(), **report, 'slot_charged': False})
    print(json.dumps({'files': [{k: row[k] for k in ('file', 'sha256', 'reason')} for row in rows], 'slot_charged': False}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('preview', 'check', 'deliver', 'verify'))
    parser.add_argument('batch')
    parser.add_argument('jobs', nargs='+', choices=ITEMS)
    parser.add_argument('--attempt', type=int, default=1)
    args = parser.parse_args()
    with (HERE / 'monday-handoff.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        main(args.mode, args.batch, args.jobs, args.attempt)
