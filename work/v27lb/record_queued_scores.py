"""Record the user's five already-reserved scores without a second budget debit."""
import argparse
import json
from datetime import datetime
from zoneinfo import ZoneInfo

from record_last_two_scores import BUS, ROOT, load, sha

ITEMS = [
    ('01', 'v26a-g1d-final-public-01', 58.14, 'v277', 'F5-init'),
    ('02', 'v26a-g1d-c1440-public-01', 57.72, 'v277', 'F5-init'),
    ('03', 'v26a-soup-g1a-g1b-public-02', 55.67, 'v277', 'F4-init'),
    ('09', 'v26a-g1g-first-public-01', 57.29, 'v279-r01', 'F5-init'),
    ('10', 'v26a-soup-g1d-first-final-public-01', 57.95, 'v279-r01', 'F5-init'),
]
QUOTE = '1 : 58.14, 2 : 57.72, 3 : 55.67, 9 : 57.29, 10 : 57.95'
BATCH = ROOT / 'outputs/public/v27lb-queued-scores-20261115-2338.json'


def records():
    queue = load(ROOT / 'outputs/public/v27lb-user-queue-20261115-2255.json')
    best = load(ROOT / 'outputs/public/v26a-g1d-first-public-01.score.json')
    assert best['public_score'] == 57.65 and sha(ROOT / best['file']) == best['sha256']
    reference = {r['id']: r for r in map(json.loads, (ROOT / best['file']).read_text().splitlines())}
    rows = []
    for number, job, value, suffix, line in ITEMS:
        queued = next(row for row in queue['files'] if row['number'] == number)
        file = ROOT / queued['file']
        check = BUS / 'C' / f'v27C-{job}-delivery-{suffix}.json'
        review = load(check)
        assert review['verdict'] == 'GO' and review['job'] == job
        assert sha(file) == queued['sha256'] == review['sha256'] == sha(ROOT / review['file'])
        assert review['kit_validation']['samples'] == 634 and review['kit_validation']['kit_validation_exit'] == 0
        assert review['collection_sha256'] == sha(ROOT / 'outputs/kaggle' / job / 'collected/collection.json')
        assert review['plan_sha256'] == sha(ROOT / 'outputs/kaggle' / job / 'launch/plan.local.json')
        predicted = {r['id']: r for r in map(json.loads, file.read_text().splitlines())}
        assert len(predicted) == 634 and predicted.keys() == reference.keys()
        same = sum(predicted[key]['state_hash'] == reference[key]['state_hash'] for key in reference)
        counts = review['counters']
        timing = counts['timeouts_at_50s'] <= 1 and counts['samples_over_27_5s_on_t4'] <= 70
        rows.append({'session': 'V27LB', 'metric': 'public', 'job': job, 'number': number,
            'public_score': value, 'value': value, 'source': 'user_report: ' + QUOTE,
            'submitted_at': None, 'submission_confirmed': True, 'file': queued['file'], 'sha256': sha(file),
            'checker': str(check.relative_to(ROOT)), 'checker_sha256': sha(check),
            'controller_commit': review['source_commit'], 'spec': review['spec'], 'checkpoint': review['checkpoint'],
            'collection_sha256': review['collection_sha256'], 'timeouts_at_50s': counts['timeouts_at_50s'],
            'T4_samples_over_27_5s': counts['samples_over_27_5s_on_t4'],
            'a152_delta': review['A152']['delta'], 'A152': review['A152'], 'init_line': line,
            'identity_to_g1d_first_pct': same * 100 / 634, 'identity_samples': 634, 'timing_eligible': timing,
            'swap_eligible': value >= 58.15 and timing, 'budget_already_reserved': True,
            'budget_debit_this_report': 0, 'portal_independently_verified': False,
            'assistant_portal_upload_performed': False, 'used_for_training': False,
            'used_for_per_sample_tuning': False, 'final_selection': False})
    return rows


def main(check):
    rows = records()
    stamp = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
    budget_path, now_path, public_path = [BUS / n for n in ('PUBLIC-BUDGET.md', 'V27B-NOW.md', 'PUBLIC.md')]
    budget, now = budget_path.read_text(), now_path.read_text()
    assert budget.startswith('Sun left 0 / 12 | Mon left 20 / 20\n')
    assert not any(row['swap_eligible'] for row in rows)
    if check:
        assert load(BATCH)['user_message_verbatim'] == QUOTE
        public = public_path.read_text()
        pins = []
        for row in rows:
            path = ROOT / 'outputs/public' / (row['job'] + '.score.json')
            record = load(path)
            assert all(record[key] == value for key, value in row.items())
            assert record['user_report_sha256'] == sha(BATCH)
            assert f"| {row['job']} | {row['public_score']:.2f} |" in now
            assert any(row['file'] in line and f"{row['public_score']:.2f}; user reported" in line for line in budget.splitlines())
            assert any(row['sha256'] in line and f"| {row['public_score']:.2f} |" in line for line in public.splitlines())
            pins.append({'job': row['job'], 'score': row['public_score'], 'receipt_sha256': sha(path)})
        target = BUS / 'C/v27C-v27lb-queued-scores-2338.json'
        assert not target.exists()
        target.write_text(json.dumps({'time': stamp, 'verdict': 'GO', 'records': pins,
            'Sunday_unallocated': 0, 'Monday_remaining': 20, 'new_budget_debits': 0,
            'highest_public': 58.14, 'shipping_default': 57.65, 'swap_threshold': 58.15,
            'LB2A_changed': False, 'portal_independently_verified': False}, indent=2) + '\n')
        print(json.dumps({'verdict': 'GO', 'scores': [row['public_score'] for row in rows], 'new_debits': 0, 'swap': False}))
        return
    assert not BATCH.exists()
    for row in rows:
        assert not (ROOT / 'outputs/public' / (row['job'] + '.score.json')).exists()
        line = next(line for line in budget.splitlines() if '| ' + row['file'] + ' |' in line)
        assert 'User queued; reserved' in line
    BATCH.write_text(json.dumps({'time': stamp, 'user_message_verbatim': QUOTE,
        'scores': {row['number']: row['public_score'] for row in rows},
        'new_budget_debits': 0, 'submission_times': None}, indent=2) + '\n')
    lines = budget.splitlines()
    for row in rows:
        path = ROOT / 'outputs/public' / (row['job'] + '.score.json')
        path.write_text(json.dumps({**row, 'time': stamp, 'user_report_copy': str(BATCH.relative_to(ROOT)),
                                   'user_report_sha256': sha(BATCH)}, indent=2) + '\n')
        index = next(i for i, line in enumerate(lines) if '| ' + row['file'] + ' |' in line)
        fields = lines[index].split('|')
        fields[-2] = f" {row['public_score']:.2f}; user reported {stamp}; reserved slot, no second debit; submission time unspecified "
        lines[index] = '|'.join(fields)
    budget_path.write_text('\n'.join(lines) + '\n')
    with public_path.open('a') as stream:
        stream.write(f'\n\n## [V27B] Five reserved-file scores {stamp}\n\n'
            '| File | Job | SHA256 | Public | Delta vs57.65 | Timeout50 | T4slow |\n'
            '|---|---|---|---:|---:|---:|---:|\n')
        for row in rows:
            stream.write(f"| {row['file']} | {row['job']} | {row['sha256']} | {row['public_score']:.2f} | {row['public_score']-57.65:+.2f} | {row['timeouts_at_50s']} | {row['T4_samples_over_27_5s']} |\n")
        stream.write('All12 Sunday files now scored. Sun0/Mon20 unchanged. Highest public58.14 is below fixed swap58.15; shipping default57.65 and LB2A unchanged. No new slot debit or portal timestamp inferred.\n')
    lines = now.splitlines()
    lines[0] = stamp + ' v27.9 lane B ACTIVE'
    for i, line in enumerate(lines):
        if line.startswith('Sun'):
            lines[i] = 'Sun0/12 unallocated, Mon20/20. All12 Sunday files scored; latest01=58.14/02=57.72/03=55.67/09=57.29/10=57.95. Five prior reservations were not charged again.'
        elif line.startswith('B1:'):
            lines[i] = 'B1: highest public58.14 G1d-final (+0.49) misses fixed58.15 swap bar by0.01; no rounding/promotion. Shipping default remains G1d-first57.65; LB2A unchanged. All12 score records checked separately.'
        elif line.startswith('B2 exports:'):
            lines[i] = 'B2 exports: top2 scored timing-eligible are G1d-final58.14 (acc1 export QUEUED) and c1440=57.72 (export preparation needed next). Soup(a,b)55.67 export acc21 already QUEUED; no duplicate push.'
    header = next(i for i, line in enumerate(lines) if line.startswith('| Scored job |'))
    end = next(i for i in range(header+2, len(lines)) if not lines[i].startswith('|'))
    ranked = lines[header+2:end]
    for row in rows:
        ranked.append(f"| {row['job']} | {row['public_score']:.2f} | {row['public_score']-57.65:+.2f} | {row['identity_to_g1d_first_pct']:.4f}% | {row['timeouts_at_50s']} | {row['T4_samples_over_27_5s']} | {row['a152_delta']} | {row['init_line']} | {'yes' if row['timing_eligible'] else 'no'} |")
    ranked.sort(key=lambda line: -float(line.split('|')[2].strip()))
    lines[header+2:end] = ranked
    now_path.write_text('\n'.join(lines) + '\n')
    print(json.dumps({'recorded': [row['public_score'] for row in rows], 'new_debits': 0, 'swap': False}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    main(parser.parse_args().check)
