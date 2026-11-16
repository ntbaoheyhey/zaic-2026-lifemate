"""Prepare/check a user-facing copy of an actual W4b public file; no slot debit."""
import argparse
import json
import shutil
from common import ROOT, HERE, job, load, sha, write, now
from measure_public import raw

FILENAMES = {'s81': '19-s81-c720-c1080.jsonl', 's82': '20-s82-c720-final.jsonl',
             's83': '21-s83-four-checkpoints.jsonl'}


def diversity(file):
    predictions = raw.read_rows([file]); assert len(predictions) == 634
    rows = []
    for other in raw.all_scored():
        prior = raw.read_rows([ROOT / other['file']]); assert predictions.keys() == prior.keys()
        identical = sum(predictions[k]['state_hash'] == prior[k]['state_hash'] for k in predictions)
        rows.append({**other, 'identical': identical, 'identity_pct': identical * 100 / 634})
    return rows


def prepare(key, checker=False):
    assert key in FILENAMES
    check_path = ROOT / 'outputs/handoff/v22/C' / ('v27C-' + job(key) + '-delivery-v281.json')
    review = load(check_path)
    assert review['verdict'] == 'GO' and review['separate_checker'] and review['delivery_verdict'] == 'GO'
    assert review['kit_validation']['samples'] == 634 and review['kit_validation']['kit_validation_exit'] == 0
    original = ROOT / review['file']; assert sha(original) == review['sha256']
    copies = diversity(original)
    assert max(r['identity_pct'] for r in copies) < 98, 'A newly scored file makes this redundant'
    out = ROOT / 'outputs/public/v28.1-mon' / FILENAMES[key]
    if checker:
        produced = load(HERE / 'handoff' / (key + '-produced.json'))
        assert produced['sha256'] == sha(out) == sha(original)
        assert produced['file'] == str(out.relative_to(ROOT)) and produced['public_score'] is None
        assert produced['delivery_checker_sha256'] == sha(check_path)
    else:
        assert not out.exists(), 'Preserve any earlier public copy'
        out.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(original, out)
        assert out.read_bytes() == original.read_bytes()
    report = {'time': now().isoformat(), 'candidate': key, 'job': job(key),
        'verdict': 'GO' if checker else 'PRODUCED_AWAIT_CHECKER', 'separate_checker': checker,
        'file': str(out.relative_to(ROOT)), 'sha256': sha(out), 'samples': 634,
        'delivery_checker_sha256': sha(check_path), 'scored_identity_comparisons': copies,
        'max_scored_identity_pct': max(r['identity_pct'] for r in copies),
        'public_score': None, 'budget_debit': 0, 'handed_to_user': False,
        'timeouts_at_50s': review['counters']['timeouts_at_50s'],
        'T4_over_27_5s': review['counters']['samples_over_27_5s_on_t4'],
        'scope': 'Exact file ready for user submission; score/submission confirmation remains required'}
    target = ROOT / 'outputs/handoff/v22/C' / f'v27C-{key}-public-handoff-v281.json' if checker else HERE / 'handoff' / (key + '-produced.json')
    write(target, report)
    print(json.dumps({k: report[k] for k in ('candidate', 'verdict', 'file', 'sha256', 'max_scored_identity_pct', 'timeouts_at_50s', 'T4_over_27_5s')}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('candidate', choices=sorted(FILENAMES))
    parser.add_argument('--checker', action='store_true'); args = parser.parse_args()
    prepare(args.candidate, args.checker)
