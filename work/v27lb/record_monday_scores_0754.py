"""Record exactly the user's 15/17/14 screenshot; separately check and propose c720."""
import argparse
import hashlib
import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[4]
BUS = ROOT / 'outputs/handoff/v22'
HERE = Path(__file__).parent
BATCH = ROOT / 'outputs/public/v27lb-monday-scores-20261116-0754.json'
CHECK = BUS / 'C/v27C-v27lb-monday-scores-0754.json'
IMAGE = Path('/var/folders/lc/mz_cryms1dx3rc8w3gy5ksfw0000gp/T/TemporaryItems/NSIRD_screencaptureui_vqUacR/Screenshot 2026-11-16 at 07.54.54.png')
QUOTE = '15 nộp đầu tới 17 và 14,'
ITEMS = [
    ('15', 'g1d-c720', 'retained-c720', 58.33, '07:54:15', '97070fce-ca0e-44f5-b2ba-8ca11b921cca'),
    ('17', 'g1d-c1080', 'retained-c1080', 57.89, '07:54:33', '534044a1-ea4f-459f-b40c-02e59af03529'),
    ('14', 'soup-g1d-first-g1g-first', 'pilot-first-pair', 57.53, '07:54:50', '76230d93-fe49-4fb9-8193-8a0d5f150eb7'),
]


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def now():
    return datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()


def write(path, data):
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')
    temporary.replace(path)


def records():
    best = load(ROOT / 'outputs/public/v26a-g1d-first-public-01.score.json')
    assert sha(ROOT / best['file']) == best['sha256']
    reference = {r['id']: r for r in map(json.loads, (ROOT / best['file']).read_text().splitlines())}
    rows = []
    for number, suffix, batch, value, clock, portal_id in ITEMS:
        job = 'v27lb-' + suffix + '-public-01'
        handoff_path = BUS / 'C' / f'v27C-v27lb-monday-{batch}-handoff.json'
        handoff = load(handoff_path)
        assert handoff['verdict'] == 'GO'
        bound = next(r for r in handoff['rows'] if r['job'] == job)
        review_path = ROOT / bound['checker']
        review = load(review_path)
        assert sha(review_path) == bound['checker_sha256']
        assert review['job'] == job and review['verdict'] == review['delivery_verdict'] == 'GO'
        assert review['kit_validation']['samples'] == 634
        assert review['kit_validation']['kit_validation_exit'] == 0
        file = ROOT / bound['file']
        assert file.name.startswith(number + '-')
        assert sha(file) == bound['sha256'] == review['sha256'] == sha(ROOT / review['file'])
        predicted = list(map(json.loads, file.read_text().splitlines()))
        assert len(predicted) == 634 and {r['id'] for r in predicted} == reference.keys()
        identical = sum(r['state_hash'] == reference[r['id']]['state_hash'] for r in predicted)
        counters = review['counters']
        timing = counters['timeouts_at_50s'] <= 1 and counters['samples_over_27_5s_on_t4'] <= 70
        rows.append({
            'session': 'V27LB', 'metric': 'public', 'number': number, 'job': job,
            'public_score': value, 'value': value, 'source': 'user screenshot and chronological order: ' + QUOTE,
            'submitted_at': '2026-11-16T' + clock + '+07:00', 'submission_confirmed': True,
            'portal_submission_id': portal_id, 'file': bound['file'], 'sha256': sha(file),
            'checker': bound['checker'], 'checker_sha256': sha(review_path),
            'handoff_receipt': str(handoff_path.relative_to(ROOT)), 'handoff_sha256': sha(handoff_path),
            'controller_commit': review['source_commit'], 'spec': review['spec'], 'checkpoint': review['checkpoint'],
            'timeouts_at_50s': counters['timeouts_at_50s'],
            'T4_samples_over_27_5s': counters['samples_over_27_5s_on_t4'],
            'A152': review['A152'], 'a152_delta': review['A152']['delta'], 'init_line': 'F5-init',
            'identity_to_g1d_first_pct': identical * 100 / 634, 'identity_samples': 634,
            'timing_eligible': timing, 'swap_eligible': Decimal(str(value)) >= Decimal('58.15') and timing,
            'budget_debit_this_report': 1, 'portal_independently_verified': False,
            'assistant_portal_upload_performed': False, 'used_for_training': False,
            'used_for_per_sample_tuning': False, 'final_selection': False,
        })
    assert [r['swap_eligible'] for r in rows] == [True, False, False]
    return rows


def main(mode):
    rows = records()
    stamp = now()
    image_sha = sha(IMAGE)
    if mode == 'smoke':
        assert [r['number'] for r in rows] == ['15', '17', '14']
        assert rows[0]['timeouts_at_50s'] == 0 and rows[0]['T4_samples_over_27_5s'] == 62
        assert Decimal('58.14') < Decimal('58.15') <= Decimal(str(rows[0]['public_score']))
        print(json.dumps({'smoke': 'PASS', 'writes': False, 'scores': [r['public_score'] for r in rows]}))
        return
    budget_path = BUS / 'PUBLIC-BUDGET.md'
    state_path = BUS / 'V27B-NOW.md'
    if mode == 'produce':
        assert not BATCH.exists() and not CHECK.exists() and not (BUS / 'LB2A.json').exists()
        assert budget_path.read_text().startswith('Sun left 0 / 12 | Mon left 20 / 20\n')
        lines = budget_path.read_text().splitlines()
        for row in rows:
            assert not (ROOT / 'outputs/public' / (row['job'] + '.score.json')).exists()
            match = [i for i, line in enumerate(lines) if '| ' + row['file'] + ' |' in line]
            assert len(match) == 1 and 'Handed; awaiting user report; not charged' in lines[match[0]]
        write(BATCH, {'time': stamp, 'user_message_verbatim': QUOTE, 'screenshot_name': IMAGE.name,
                      'screenshot_sha256': image_sha, 'chronological_order': ['15', '17', '14'],
                      'scores': [58.33, 57.89, 57.53], 'new_budget_debits': 3, 'Monday_remaining': 17})
        for row in rows:
            write(ROOT / 'outputs/public' / (row['job'] + '.score.json'),
                  {**row, 'time': stamp, 'user_report_copy': str(BATCH.relative_to(ROOT)), 'user_report_sha256': sha(BATCH)})
            index = next(i for i, line in enumerate(lines) if '| ' + row['file'] + ' |' in line)
            fields = lines[index].split('|')
            fields[-2] = f" {row['public_score']:.2f}; submitted {row['submitted_at']}; user screenshot; charged once "
            lines[index] = '|'.join(fields)
        lines[0] = 'Sun left 0 / 12 | Mon left 17 / 20'
        budget_path.write_text('\n'.join(lines) + '\n')
        with (BUS / 'PUBLIC.md').open('a') as stream:
            stream.write(f'\n\n## [V27B] Monday user scores {stamp}\n\n| File | Job | SHA256 | Public | Delta vs57.65 | Timeout50 | T4slow |\n|---|---|---|---:|---:|---:|---:|\n')
            for row in rows:
                stream.write(f"| {row['file']} | {row['job']} | {row['sha256']} | {row['public_score']:.2f} | {row['public_score'] - 57.65:+.2f} | {row['timeouts_at_50s']} | {row['T4_samples_over_27_5s']} |\n")
            stream.write('User chronology15->17->14 matches screenshot timestamps07:54:15/33/50. Three Monday slots charged once; Sun0/Mon17. c72058.33 qualifies for B1; separate score checker follows. No independent portal access or final image selection.\n')
        lines = state_path.read_text().splitlines()
        header = next(i for i, line in enumerate(lines) if line.startswith('| Scored job |'))
        end = next(i for i in range(header + 2, len(lines)) if not lines[i].startswith('|'))
        ranked = lines[header + 2:end]
        for row in rows:
            ranked.append(f"| {row['job']} | {row['public_score']:.2f} | {row['public_score']-57.65:+.2f} | {row['identity_to_g1d_first_pct']:.4f}% | {row['timeouts_at_50s']} | {row['T4_samples_over_27_5s']} | {row['a152_delta']} | F5-init | {'yes' if row['timing_eligible'] else 'no'} |")
        lines[header + 2:end] = sorted(ranked, key=lambda line: -float(line.split('|')[2]))
        lines[0] = stamp + ' v27.9 lane B ACTIVE'
        state_path.write_text('\n'.join(lines) + '\n')
        print(json.dumps({'produced': [r['public_score'] for r in rows], 'Monday_remaining': 17}))
        return
    assert mode == 'check' and not CHECK.exists() and not (BUS / 'LB2A.json').exists()
    batch = load(BATCH)
    assert batch['screenshot_sha256'] == image_sha and batch['user_message_verbatim'] == QUOTE
    assert batch['scores'] == [58.33, 57.89, 57.53] and batch['new_budget_debits'] == 3
    assert budget_path.read_text().startswith('Sun left 0 / 12 | Mon left 17 / 20\n')
    pins = []
    for row in rows:
        path = ROOT / 'outputs/public' / (row['job'] + '.score.json')
        saved = load(path)
        assert all(saved[k] == v for k, v in row.items()) and saved['user_report_sha256'] == sha(BATCH)
        assert f"| {row['job']} | {row['public_score']:.2f} |" in state_path.read_text()
        assert any(row['file'] in line and str(row['public_score']) in line and 'charged once' in line for line in budget_path.read_text().splitlines())
        assert any(row['sha256'] in line and f"| {row['public_score']:.2f} |" in line for line in (BUS / 'PUBLIC.md').read_text().splitlines())
        pins.append({'job': row['job'], 'score': row['public_score'], 'receipt_sha256': sha(path)})
    leader = rows[0]
    export_job = 'v27lb-g1d-c720-merge-01'
    work = HERE / 'exports' / export_job
    plan_check = BUS / 'C' / f'v27C-{export_job}-plan.json'
    plan_review = load(plan_check)
    assert plan_review['verdict'] == 'GO' and plan_review['public_sha256'] == leader['sha256']
    assert plan_review['preflight_sha256'] == sha(work / 'preflight.json')
    write(CHECK, {'time': stamp, 'verdict': 'GO', 'records': pins, 'new_budget_debits': 3,
                  'Monday_remaining': 17, 'screenshot_sha256': image_sha,
                  'scope': 'User evidence, file hashes, checked bindings and accounting; not independent portal access.',
                  'separate_checker': True, 'raw_state_identity_recounted': True})
    write(BUS / 'LB2A.json', {
        'time': now(), 'candidate_job': leader['job'], 'public_score': leader['public_score'],
        'file': leader['file'], 'sha256': leader['sha256'], 'binding_receipt': leader['checker'],
        'binding_receipt_sha256': leader['checker_sha256'], 'score_receipt': str(CHECK.relative_to(ROOT)),
        'score_receipt_sha256': sha(CHECK), 'timeouts50': 0, 't4_slow': 62,
        'a152_delta': leader['a152_delta'], 'controller_commit': leader['controller_commit'],
        'checkpoint': leader['checkpoint'], 'config': leader['spec']['controller'],
        'weights_source': {'training_job': leader['checkpoint']['job'], 'checkpoint_prefix': leader['checkpoint']['prefix'],
                           'export_preflight': str((work / 'preflight.json').relative_to(ROOT)),
                           'export_plan': str((work / 'plan.local.json').relative_to(ROOT)),
                           'export_plan_checker': str(plan_check.relative_to(ROOT))},
        'export_status': 'PLAN_GO_AWAIT_LAUNCH', 'export_job': export_job, 'checker': 'GO',
        'scope': 'Candidate proposal and checked public binding only; A owns image/parity and18:00 final selection.',
        'final_selection': False, 'model_freeze': '2026-11-16T18:00:00+07:00',
    })
    print(json.dumps({'verdict': 'GO', 'candidate': leader['job'], 'public': 58.33, 'LB2A_written': True, 'Mon_left': 17}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('smoke', 'produce', 'check'))
    main(parser.parse_args().mode)
