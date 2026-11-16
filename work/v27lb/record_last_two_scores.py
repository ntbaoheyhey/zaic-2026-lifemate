"""Record and separately verify the user's11=55.69,12=55.93 report once."""
import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).parent
BUS = ROOT / 'outputs/handoff/v22'
BATCH = ROOT / 'outputs/public/v27lb-last-two-scores-20261115-2327.json'
QUOTE = '11 và 12 lần lượt là 55.69 và 55.93'
ITEMS = [('11-f5-recovery-date.jsonl', 'v26d-f5-public-recovery-date-v27-01', 55.69, 'F5-init'),
         ('12-g1c-first.jsonl', 'v26a-g1c-first-public-01', 55.93, 'F4-init')]
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()


def raw_records():
    best_record = load(ROOT / 'outputs/public/v26a-g1d-first-public-01.score.json')
    best_file = ROOT / best_record['file']
    assert sha(best_file) == best_record['sha256'] and best_record['public_score'] == 57.65
    best = {r['id']: r for r in map(json.loads, best_file.read_text().splitlines())}
    rows = []
    for filename, job, score, line in ITEMS:
        file = ROOT / 'outputs/public/v27.9-nop-tiep' / filename
        handoff = load(file.with_suffix('.handoff.json'))
        checker = ROOT / handoff['checker']
        review = load(checker)
        assert handoff['job'] == review['job'] == job
        assert review['verdict'] == review['delivery_verdict'] == 'GO'
        assert sha(file) == handoff['sha256'] == review['sha256'] == sha(ROOT / review['file'])
        assert sha(checker) == handoff['checker_sha256']
        assert review['kit_validation']['samples'] == 634 and review['kit_validation']['kit_validation_exit'] == 0
        assert review['collection_sha256'] == sha(ROOT / 'outputs/kaggle' / job / 'collected/collection.json')
        assert review['plan_sha256'] == sha(ROOT / 'outputs/kaggle' / job / 'launch/plan.local.json')
        predicted = {r['id']: r for r in map(json.loads, file.read_text().splitlines())}
        assert predicted.keys() == best.keys() and len(predicted) == 634
        same = sum(predicted[key]['state_hash'] == best[key]['state_hash'] for key in best)
        counts = review['counters']
        row = {'session': 'V27LB', 'metric': 'public', 'job': job, 'public_score': score, 'value': score,
            'source': 'user_report: ' + QUOTE, 'submitted_at': None, 'submission_confirmed': True,
            'file': str(file.relative_to(ROOT)), 'sha256': sha(file),
            'checker': str(checker.relative_to(ROOT)), 'checker_sha256': sha(checker),
            'controller_commit': review['source_commit'], 'spec': review['spec'],
            'collection_sha256': review['collection_sha256'],
            'timeouts_at_50s': counts['timeouts_at_50s'],
            'T4_samples_over_27_5s': counts['samples_over_27_5s_on_t4'],
            'a152_delta': review['A152']['delta'], 'A152': review['A152'], 'init_line': line,
            'identity_to_g1d_first_pct': same * 100 / 634, 'identity_samples': 634,
            'timing_eligible': counts['timeouts_at_50s'] <= 1 and counts['samples_over_27_5s_on_t4'] <= 70,
            'budget': 'v27.9 Sunday; consumes one of the final two unallocated slots',
            'portal_independently_verified': False, 'assistant_portal_upload_performed': False,
            'used_for_training': False, 'used_for_per_sample_tuning': False, 'final_selection': False}
        if 'checkpoint' in review:
            row['checkpoint'] = review['checkpoint']
        rows.append(row)
    return rows


def main(check):
    rows = raw_records()
    stamp = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
    budget_path, now_path, public_path = [BUS / name for name in ('PUBLIC-BUDGET.md', 'V27B-NOW.md', 'PUBLIC.md')]
    budget, now, public = budget_path.read_text(), now_path.read_text(), public_path.read_text()
    queued = load(ROOT / 'outputs/public/v27lb-user-queue-20261115-2255.json')
    for row in queued['files']:
        line = next(line for line in budget.splitlines() if '| ' + row['file'] + ' |' in line)
        assert row['sha256'] in line and 'User queued; reserved' in line
    if check:
        report = load(BATCH)
        assert report['user_message_verbatim'] == QUOTE and report['scores'] == [55.69, 55.93]
        assert budget.startswith('Sun left 0 / 12 | Mon left 20 / 20\n')
        receipts = []
        for row in rows:
            path = ROOT / 'outputs/public' / (row['job'] + '.score.json')
            record = load(path)
            assert all(record[key] == value for key, value in row.items())
            assert record['user_report_sha256'] == sha(BATCH)
            assert f"| {row['job']} | {row['public_score']:.2f} |" in now
            assert any(row['file'] in line and f"{row['public_score']:.2f}; user reported" in line for line in budget.splitlines())
            assert any(row['sha256'] in line and f"| {row['public_score']:.2f} |" in line for line in public.splitlines())
            receipts.append({'job': row['job'], 'score': row['public_score'], 'sha256': row['sha256'], 'receipt_sha256': sha(path)})
        target = BUS / 'C/v27C-v27lb-last-two-scores-2327.json'
        assert not target.exists()
        target.write_text(json.dumps({'time': stamp, 'verdict': 'GO', 'records': receipts,
            'Sunday_unallocated': 0, 'Monday_remaining': 20, 'prior_five_queue_reservations_preserved': True,
            'scope': 'Exact user-report mapping and local bindings; no independent portal access.',
            'best_remains': 57.65, 'LB2A_changed': False}, indent=2) + '\n')
        print(json.dumps({'verdict': 'GO', 'scores': [55.69, 55.93], 'Sun_left': 0, 'Mon_left': 20}))
        return
    assert not BATCH.exists() and budget.startswith('Sun left 2 / 12 | Mon left 20 / 20\n')
    for row in rows:
        assert not (ROOT / 'outputs/public' / (row['job'] + '.score.json')).exists()
    BATCH.write_text(json.dumps({'time': stamp, 'user_message_verbatim': QUOTE, 'scores': [55.69, 55.93],
        'files': [row['file'] for row in rows], 'submission_times': None,
        'Sunday_unallocated': 0, 'Monday_remaining': 20,
        'reserved_unscored_files': ['01', '02', '03', '09', '10']}, indent=2) + '\n')
    lines = budget.splitlines()
    lines[0] = 'Sun left 0 / 12 | Mon left 20 / 20'
    for row in rows:
        record = {**row, 'time': stamp, 'user_report_copy': str(BATCH.relative_to(ROOT)), 'user_report_sha256': sha(BATCH)}
        path = ROOT / 'outputs/public' / (row['job'] + '.score.json')
        path.write_text(json.dumps(record, indent=2) + '\n')
        index = next(i for i, line in enumerate(lines) if '| ' + row['file'] + ' |' in line)
        fields = lines[index].split('|')
        fields[-2] = f" {row['public_score']:.2f}; user reported {stamp}; submission time unspecified "
        lines[index] = '|'.join(fields)
    lines += ['', f'[V27B] {stamp}:11=55.69,12=55.93 consume the final2 unallocated Sunday slots. Five queued reservations01/02/03/09/10 stay unchanged; no double charge. Monday20.']
    budget_path.write_text('\n'.join(lines) + '\n')
    with public_path.open('a') as stream:
        stream.write(f'\n\n## [V27B] Last two Sunday scores {stamp}\n\n'
            '| File | Job | SHA256 | Public | Delta vs57.65 | Timeout50 | T4slow |\n'
            '|---|---|---|---:|---:|---:|---:|\n')
        for row in rows:
            stream.write(f"| {row['file']} | {row['job']} | {row['sha256']} | {row['public_score']:.2f} | {row['public_score'] - 57.65:+.2f} | {row['timeouts_at_50s']} | {row['T4_samples_over_27_5s']} |\n")
        stream.write('User-reported scores; portal timestamps unspecified. No remaining unallocated Sunday slots; five queued reservations unchanged. BEST57.65 and LB2A unchanged.\n')
    lines = now.splitlines()
    lines[0] = stamp + ' v27.9 lane B ACTIVE'
    for i, line in enumerate(lines):
        if line.startswith('Sun'):
            lines[i] = 'Sun0/12 unallocated, Mon20/20. 01/02/03/09/10 user-queued/reserved and unscored; never charge them again. Seven files scored; latest11=55.69,12=55.93.'
        elif line.startswith('P last two '):
            lines[i] = 'P last two SCORED:11 F5 recovery/date55.69;12 G1c-first55.93. No more Sunday handoffs. Exact receipts and separate score checker; public timestamps unspecified.'
    header = next(i for i, line in enumerate(lines) if line.startswith('| Scored job |'))
    end = next(i for i in range(header + 2, len(lines)) if not lines[i].startswith('|'))
    ranked = lines[header + 2:end]
    for row in rows:
        ranked.append(f"| {row['job']} | {row['public_score']:.2f} | {row['public_score'] - 57.65:+.2f} | {row['identity_to_g1d_first_pct']:.4f}% | {row['timeouts_at_50s']} | {row['T4_samples_over_27_5s']} | {row['a152_delta']} | {row['init_line']} | {'yes' if row['timing_eligible'] else 'no'} |")
    ranked.sort(key=lambda line: -float(line.split('|')[2].strip()))
    lines[header + 2:end] = ranked
    now_path.write_text('\n'.join(lines) + '\n')
    print(json.dumps({'recorded': [55.69, 55.93], 'Sun_left': 0, 'Mon_left': 20, 'best': 57.65}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    main(parser.parse_args().check)
