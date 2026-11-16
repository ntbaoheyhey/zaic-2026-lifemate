"""Use the existing independent full-parity verdict when choosing after all jobs."""
from common import ROOT, HERE, load, sha
from aggregate_parity import decision


def parity_review(key):
    path = ROOT / f'outputs/handoff/v22/C/v27C-{key}-full-parity-v281.json'
    assert path.exists(), f'Wait for independent full-parity review: {key}'
    review = load(path)
    assert review['candidate'] == key and review['separate_checker'] is True
    assert review['producer_metrics_read'] is False
    source_check = ROOT / f'outputs/handoff/v22/C/v27C-{key}-parity-source-v281.json'
    assert review['source_checker_sha256'] == sha(source_check)
    assert load(source_check)['verdict'] == 'GO'
    assert review['qualified_release_sha256'] == sha(HERE / f'qualification/{key}/source/release.json')
    report_path = HERE / f'qualification/{key}/parity-checker/parity.json'
    assert ROOT / review['parity_report'] == report_path
    assert review['parity_sha256'] == sha(report_path)
    report = load(report_path)
    assert report['timeouts_at_50s'] == review['timeouts_at_50s']
    assert report['T4_over_27_5s'] == review['T4_over_27_5s']
    identity, timing = decision(report, review['timeouts_at_50s'], review['T4_over_27_5s'])
    assert identity == review['identity_gate_pass']
    assert timing == review['timing_ship_gate_pass'] == review['timing_ship_gate_authorized']
    assert review['timing_exception_user_approved'] is False
    assert report['timing_acceptance']['user_approved'] is False
    assert review['verdict'] == ('GO' if identity and timing else 'NO-GO')
    expected = {r['job'] for r in load(HERE / 'parity-registry.json')['jobs'] if r['candidate'] == key}
    assert len(expected) == 5 and set(review['raw_evidence']) == expected
    for job, pins in review['raw_evidence'].items():
        raw = ROOT / f'outputs/handoff/v22/C/v27C-{job}-raw-v281.json'
        collected = ROOT / f'outputs/kaggle/{job}/collected/collection.json'
        assert pins['raw_checker_sha256'] == sha(raw)
        assert pins['collection_sha256'] == sha(collected) == load(raw)['collection_sha256']
        assert load(raw)['verdict'] == 'GO' and load(raw)['separate_checker'] is True
    return {'parity_qualified': identity and timing, 'parity_status': review['verdict'],
            'parity_checker_sha256': sha(path), 'parity_report_sha256': sha(report_path),
            'parity_identity_pass': identity, 'parity_timing_pass': timing,
            'parity_timeouts_at_50s': review['timeouts_at_50s'], 'parity_T4_over_27_5s': review['T4_over_27_5s']}


def qualified_leaderboard(rows):
    qualified = []
    for row in rows:
        actual = dict(row)
        if row['eligible']:
            actual.update(parity_review(row['candidate']))
            actual['final_eligible'] = actual['parity_qualified']
        else:
            actual.update(final_eligible=False, parity_status='NOT_NEEDED_FOR_SCORE_REJECTED_CANDIDATE')
        qualified.append(actual)
    eligible = [r for r in qualified if r['final_eligible']]
    eligible.sort(key=lambda r: (-r['score'], r['timeouts_at_50s'], r['T4_over_27_5s'], r['candidate']))
    return qualified, eligible[0] if eligible else None
