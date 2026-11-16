"""Exact-score admission and scheduled model selection for the one W4b swap."""
import json
from datetime import datetime
from common import ROOT, HERE, job, load, sha, write, now

BUS = ROOT / 'outputs/handoff/v22'
CUTOFF = datetime.fromisoformat('2026-11-16T17:30:00+07:00')
FREEZE = datetime.fromisoformat('2026-11-16T18:00:00+07:00')


def eligible(score, recorded, timeouts, slow, binding):
    return (binding is True and isinstance(score, (float, int)) and score >= 58.83
            and datetime.fromisoformat(recorded) <= CUTOFF
            and type(timeouts) is int and 0 <= timeouts <= 1
            and type(slow) is int and 0 <= slow <= 70)


def candidate(key):
    path = ROOT / 'outputs/public' / (job(key) + '.score.json')
    if not path.exists():
        return {'candidate': key, 'eligible': False, 'status': 'NO_REPORTED_SCORE'}
    value = load(path)
    check_path = BUS / 'C' / f'v27C-{key}-score-v281.json'
    checked = load(check_path)
    delivery_path = BUS / 'C' / f'v27C-{job(key)}-delivery-v281.json'
    delivered = load(delivery_path)
    assert checked['verdict'] == delivered['verdict'] == 'GO' and checked['separate_checker'] and delivered['separate_checker']
    assert checked['score_receipt_sha256'] == sha(path)
    assert value['sha256'] == checked['sha256'] == delivered['sha256'] == sha(ROOT / value['file'])
    assert value['public_score'] == checked['public_score']
    counts = delivered['counters']
    timeouts, slow = counts['timeouts_at_50s'], counts['samples_over_27_5s_on_t4']
    return {'candidate': key, 'status': 'SCORED', 'score': value['public_score'], 'recorded_at': value['time'],
            'file': value['file'], 'sha256': value['sha256'], 'timeouts_at_50s': timeouts, 'T4_over_27_5s': slow,
            'eligible': eligible(value['public_score'], value['time'], timeouts, slow, True),
            'score_receipt_sha256': sha(path), 'score_checker_sha256': sha(check_path),
            'delivery_checker_sha256': sha(delivery_path), 'timing_exception_user_approved': False}


def leaderboard():
    rows = [candidate(key) for key in ('s81', 's82', 's83')]
    eligible_rows = [r for r in rows if r['eligible']]
    eligible_rows.sort(key=lambda r: (-r['score'], r['timeouts_at_50s'], r['T4_over_27_5s'], r['candidate']))
    return rows, eligible_rows[0] if eligible_rows else None


def intake(key, checker=False):
    rows, best = leaderboard()
    assert best and best['candidate'] == key, 'Require the currently best exact scored and timing-eligible challenger'
    assert now() < datetime.fromisoformat('2026-11-16T22:00:00+07:00')
    export_path = BUS / 'C' / f'v27C-{job(key, "merge")}-export-metadata.json'
    dossier_path = BUS / 'C' / f'v27C-{key}-dossier-v281.json'
    exported, dossier = load(export_path), load(dossier_path)
    assert exported['verdict'] == dossier['verdict'] == 'GO'
    assert exported['separate_checker'] and dossier['separate_checker'] and dossier['complete_attachable']
    assert dossier['export_release_sha256'] == exported['release_sha256']
    record = {'candidate': key, 'selected': best, 'scoreboard': rows,
              'export_checker_sha256': sha(export_path), 'dossier_checker_sha256': sha(dossier_path),
              'export_release_sha256': exported['release_sha256'], 'purpose': 'ONE_LOCAL_WEIGHT_AND_CONTEXT_ROUTE',
              'final_selection': False, 'timing_exception_user_approved': False}
    path = HERE / 'swap-intake.json'
    if not checker:
        write(path, {'time': now().isoformat(), 'status': 'AWAIT_CHECKER', **record})
    else:
        prior = load(path)
        assert all(prior[k] == v for k, v in record.items())
        write(BUS / 'C/v27C-v281-swap-intake.json', {'time': now().isoformat(), 'verdict': 'GO',
              'separate_checker': True, 'intake_sha256': sha(path), **record})
    print(json.dumps({'candidate': key, 'verdict': 'GO' if checker else 'AWAIT_CHECKER', 'public_score': best['score']}))


def require_intake(key):
    path = HERE / 'swap-intake.json'
    reviewed = load(BUS / 'C/v27C-v281-swap-intake.json')
    assert reviewed['verdict'] == 'GO' and reviewed['separate_checker']
    assert reviewed['intake_sha256'] == sha(path)
    assert reviewed['candidate'] == load(path)['candidate'] == key
    assert candidate(key) == reviewed['selected']
    return reviewed


def require_final_choice(key):
    assert now() >= FREEZE, 'No swap image build before18:00'
    value = load(HERE / 'model-choice.json')
    review = load(BUS / 'C/v27C-v281-model-choice.json')
    assert review['verdict'] == 'GO' and review['separate_checker']
    assert review['choice_sha256'] == sha(HERE / 'model-choice.json')
    assert value['candidate'] == review['candidate'] == key
    assert datetime.fromisoformat(value['time']) >= FREEZE
    require_intake(key)


if __name__ == '__main__':
    import sys
    intake(sys.argv[1], len(sys.argv) > 2 and sys.argv[2] == '--checker')
