"""Bind the S2 Docker qualification reference to retained independently reviewed CN4 evidence."""
import copy
import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

REPO = Path(__file__).resolve().parents[3]
load = lambda path: json.loads(Path(path).read_text())
sha = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()

def contract(score, retained, delivery, config, reference_pin):
    assert score['job'] == 'v26d-f4-public-recovery-03' and score['checkpoint'] == 'F4-c6188'
    assert score['sha256'] == retained['sha256'] == retained['score_binding']['file_sha256'] == delivery['public_sha256'] == reference_pin
    assert retained['status'] == 'PASS_UNCHANGED_REVIEWED_FILE_AND_RELAYED_SCORE_BINDING'
    assert delivery['status'] == delivery['binding_status'] == delivery['delivery_status'] == 'GO'
    assert score['value'] == score['public_score'] == retained['score_binding']['value'] == 55.62
    assert score['controller_commit'] == delivery['controller_commit'] == '453ae9f1f3cafd4485cefbbfa2f75db458786f77'
    assert score['flags'] == config['flags'] == {'recover_empty_search': True, 'date_table': False, 'untranslated_fallback': False}
    assert score['max_recovery_calls'] == config['max_recovery_calls'] == 3
    assert score['samples'] == delivery['counters']['samples'] == 634
    assert score['watchdog'] == 50 and score['asr'] == 'W-PL all5036 e4'
    assert score['timeouts'] == retained['counters']['timeouts_at_50s'] == delivery['counters']['timeouts_at_50s'] <= 1
    assert score['T4_samples_over_27_5s'] == retained['counters']['samples_over_27_5s_on_t4'] == delivery['counters']['samples_over_27_5s_on_t4'] <= 70

def main():
    bus = REPO / 'outputs/handoff/v22/C'
    paths = {
        'score': REPO / 'outputs/public/v26d-f4-public-recovery-03-public.score.json',
        'retained': bus / 'v26D-CN4-unchanged-evidence-review.json',
        'delivery': bus / 'v26d-f4-public-recovery-03-independent-review-r2.json',
        'qualified': REPO / 'outputs/release/v26-s2-pre/qualification-preparation-v278/source/release.json',
        'config': REPO / 'outputs/release/v26-s2-pre/context-v279/config/controller.json',
        'plans': bus / 'v27C-S2-parity-plans-v278.json',
    }
    target = bus / 'v27C-S2-scored-reference-v279.json'
    assert not target.exists()
    records = {key: load(path) for key, path in paths.items()}
    score, retained, delivery, config = [records[key] for key in ('score', 'retained', 'delivery', 'config')]
    reference = REPO / retained['file']
    pin = sha(reference)
    contract(score, retained, delivery, config, pin)
    assert records['qualified']['reference_public_sha256'] == pin
    assert records['qualified']['controller_commit'] == score['controller_commit']
    assert records['qualified']['source_sha256']['config/controller.json'] == sha(paths['config'])
    assert records['plans']['verdict'] == 'GO' and records['plans']['source_release_sha256'] == sha(paths['qualified'])
    assert sha(paths['score']) == retained['score_binding']['receipt_sha256']
    assert sha(paths['delivery']) == retained['prior_C_delivery_review_sha256'] == score['C_review_sha256']
    evidence = {str(path.relative_to(REPO)): sha(path) for path in paths.values()}
    for mapping in ('verified_evidence', 'trace_hashes_unchanged'):
        for name, expected in retained[mapping].items():
            path = (REPO / name).resolve()
            assert path.is_relative_to(REPO) and sha(path) == expected
            evidence[name] = expected
    handoff = REPO / score['handoff_receipt']
    assert sha(handoff) == score['handoff_receipt_sha256'] == retained['D_handoff_sha256']
    evidence[str(handoff.relative_to(REPO))] = sha(handoff)
    evidence[str(reference.relative_to(REPO))] = pin
    cases = [('wrong_job', 'job', 'other'), ('wrong_score', 'value', 58.15),
             ('wrong_file', 'sha256', '0' * 64), ('wrong_cap', 'max_recovery_calls', 1),
             ('wrong_flags', 'flags', {**score['flags'], 'date_table': True}),
             ('wrong_controller', 'controller_commit', '0' * 40)]
    negative = []
    for label, field, value in cases:
        bad = copy.deepcopy(score)
        bad[field] = value
        try:
            contract(bad, retained, delivery, config, pin)
        except AssertionError:
            negative.append(label)
        else:
            raise AssertionError('Mismatched Docker scored reference accepted: ' + label)
    report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
        'verdict': 'GO', 'separate_checker': True,
        'scope': 'S2 Docker reference binding only: existing user-reported CN4 score and independently measured exact-file evidence rehashed. No new public output, score, counter measurement or delivery.',
        'rows': [{'job': score['job'], 'sha256': pin, 'user_reported_score': score['value'],
                  'controller_commit': score['controller_commit'], 'flags': score['flags'],
                  'max_recovery_calls': 3, 'counts': {
                      'timeouts_at_50s': delivery['counters']['timeouts_at_50s'],
                      'samples_over_27_5s_on_t4': delivery['counters']['samples_over_27_5s_on_t4']}}],
        'evidence': evidence, 'negative_checks': negative,
        'new_measurement': False, 'public_files_modified': False,
        'portal_independently_verified': False, 'image_approved': False,
        'script_sha256': sha(Path(__file__))}
    with target.open('x') as stream:
        json.dump(report, stream, indent=2)
        stream.write('\n')
    print(json.dumps({'verdict': 'GO', 'reference_score': 55.62,
        'files_rehashed': len(evidence), 'negative_checks': len(negative), 'image_approved': False}))

if __name__ == '__main__':
    main()
