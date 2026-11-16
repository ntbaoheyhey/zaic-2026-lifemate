"""Reconcile verified S3 weights and prepare the scheduled controller freeze."""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / p) for p in ('scripts', 'src', '.worktrees/ship/scripts')]
from autopilot_state import locked
from kaggle_claims import edit_claims
from lifemate.run_io import atomic_json

bus = root / 'outputs/handoff/v22'
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
now = lambda: datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
commit = '453ae9f1f3cafd4485cefbbfa2f75db458786f77'
ship_commit = '17eec84a224f483098595f5c8980c68b47afcb65'

def append_result(row):
    with locked(bus / 'RESULTS.jsonl'):
        old = [json.loads(s) for s in (bus / 'RESULTS.jsonl').read_text().splitlines() if s.strip()]
        if not any(x.get('metric') == row['metric'] and x.get('job') == row.get('job') for x in old):
            with (bus / 'RESULTS.jsonl').open('a') as f:
                f.write(json.dumps(row) + '\n')

def weights():
    path = bus / 'C/v27C-S3-local-weights.json'
    check = load(path)
    context = root / 'outputs/release/v27-s3/weights-export-context'
    release = load(context / 'release.json')
    producer = load(root / 'outputs/release/v27-s3/weights-collection.json')
    assert check['verdict'] == 'GO' and not check['producer_metrics_read']
    assert producer['status'] == 'MERGED_WEIGHTS_VERIFIED'
    assert sha(context / 'release.json') == check['release_sha256']
    assert release['models'] == check['models']
    total = 0
    for name, model in check['models'].items():
        for filename, size in model['files_bytes'].items():
            p = context / 'package/models' / name / filename
            assert p.is_file() and p.stat().st_size == size
            total += size
    assert total == check['model_bytes'] == 11924776957
    row = {'time': now(), 'session': 'V27', 'job': check['job'],
           'metric': 'S3-local-inference-weights-independent', 'verdict': 'GO',
           'model_bytes': total, 'checker': str(path.relative_to(root)),
           'checker_sha256': sha(path), 'release_sha256': check['release_sha256'],
           'context': str(context.relative_to(root)), 'image_approved': False,
           'parity_approved': False, 'full_model_rehash_in_checker': True}
    with edit_claims(root / 'outputs/handoff/kaggle-claims.json', timeout=30,
                     handoff=str(bus / 'V27-NOW.md')) as doc:
        c = next(c for c in doc['claims'] if c['job'] == check['job'])
        assert c['account'] == 'acc4' and c['status'] == 'done'
        c.update(local_weights_pending=False, local_weights_checker=row['checker'],
                 local_weights_checker_sha256=sha(path), local_weights_verified_at=check['time'])
    with locked(bus / 'B2A.json'):
        data = load(bus / 'B2A.json')
        data['v27_s3_local_weights'] = row
        data['updated_at'] = now()
        atomic_json(bus / 'B2A.json', data)
    append_result(row)
    print(json.dumps(row))

def prepare_freeze():
    from v26_release_config import configuration
    dest = root / 'work/v27/freeze'
    assert not (dest / 'selection.json').exists()
    dest.mkdir(exist_ok=True)
    proof_path = bus / 'C/v27C-Proof1-pre-result.json'
    proof = load(proof_path)
    assert proof['verdict'] == 'GO' and proof['identical'] == proof['samples'] == 317
    assert proof['source_commit'] == ship_commit and proof['controller_commit'] == commit
    proof_release = load(root / 'outputs/release/v26-s2-pre/proof1-pre-v27/proof1/release.json')
    pin = lambda rev, name: hashlib.sha256(subprocess.check_output(['git', 'show', rev + ':' + name], cwd=root)).hexdigest()
    controller_files = ['src/lifemate/grounding_controller.py', 'src/lifemate/native_agent.py',
                        'src/lifemate/pipeline.py', 'src/lifemate/cli.py', 'scripts/submission_entrypoint.py']
    controller_pins = {n: pin(commit, n) for n in controller_files}
    packaging_pins = {n: pin(ship_commit, n) for n in controller_files}
    for n, h in packaging_pins.items():
        assert proof_release['source_sha256']['package/' + n] == h
        assert sha(root / '.worktrees/ship' / n) == h
    diff = subprocess.check_output(['git', 'diff', commit, ship_commit, '--', *controller_files], cwd=root)
    (dest / 'packaging-vs-controller.diff').write_bytes(diff)
    configs = {}
    for name, date in [('F4-final', False), ('F5-final', False), ('G1', True)]:
        config = configuration({'recover_empty_search': True, 'date_table': date,
                                'untranslated_fallback': False}, max_recovery_calls=3)
        atomic_json(dest / (name + '.json'), config)
        configs[name] = {**config['flags'], 'max_recovery_calls': 3}
    score_files = {'v26d-f4-public-token-recovery-01': 'v26d-f4-public-token-recovery-01-public.score.json',
                   'v26a-g1d-first-public-01': 'v26a-g1d-first-public-01.score.json'}
    scores = {name: load(root / 'outputs/public' / filename)['public_score']
              for name, filename in score_files.items()}
    assert scores['v26d-f4-public-token-recovery-01'] == 55.60
    assert scores['v26a-g1d-first-public-01'] == 57.65
    row = {'time': now(), 'status': 'PREPARED_AWAIT_SCHEDULED_FREEZE_AND_C2',
        'commit': commit, 'controller_commit': commit, 'source_commit': ship_commit,
        'freeze_due': '2026-11-15T21:00:00+07:00', 'code_frozen': False,
        'flag_names': ['recover_empty_search', 'date_table', 'untranslated_fallback'],
        'per_model_default_configs': configs, 'default_config': configs['G1'],
        'controller_source_sha256': controller_pins, 'packaging_source_sha256': packaging_pins,
        'packaging_diff_sha256': sha(dest / 'packaging-vs-controller.diff'),
        'packaging_difference': 'Existing S1 production deadline handling and empty-ASR plumbing only; recovery rules unchanged. Proof1-pre uses this exact packaging source; G1 P50/P30 qualification remains required.',
        'all_off_proof': str(proof_path.relative_to(root)), 'all_off_proof_sha256': sha(proof_path),
        'rule_review': 'outputs/handoff/v22/C/v26D-D1-independent-review.json',
        'rule_review_sha256': sha(bus / 'C/v26D-D1-independent-review.json'),
        'reason': 'Token recovery55.60 is below CN4 55.62; G1d57.65 uses453ae9f1 recovery/date cap3.',
        'image_approved': False, 'final_llm_selected': False}
    atomic_json(dest / 'selection.json', row)
    print(json.dumps({'status': row['status'], 'configs': configs, 'source_commit': ship_commit}))

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('mode', choices=['weights', 'prepare-freeze'])
args = parser.parse_args()
{'weights': weights, 'prepare-freeze': prepare_freeze}[args.mode]()
