"""Rebind the c720 shipping reference to B's retained scored file and controller."""
import json
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root / 'work/v27'))
from c720_export_contract_v279 import BASE, BUS, load, sha

target = BUS / 'C/v27C-c720-scored-reference-v279.json'
assert not target.exists()
intake_path = BUS / 'C/v27C-c720-intake-v279.json'
intake = load(intake_path)
assert intake['verdict'] == 'GO' and intake['separate_checker']
snapshot = root / intake['proposal_snapshot']
assert sha(snapshot) == intake['proposal_sha256']
proposal = load(snapshot)
binding_path = root / proposal['binding_receipt']
binding = load(binding_path)
assert sha(binding_path) == intake['binding_receipt_sha256'] == proposal['binding_receipt_sha256']
assert binding['verdict'] == 'GO' and binding['separate_checker']
score_path = root / 'outputs/public/v27lb-g1d-c720-public-01.score.json'
score_check_path = root / proposal['score_receipt']
score, score_check = load(score_path), load(score_check_path)
assert score_check['verdict'] == 'GO' and score_check['separate_checker']
assert sha(score_path) == intake['score_record_sha256']
assert sha(score_check_path) == intake['score_receipt_sha256']
score_row, = [r for r in score_check['records'] if r['job'] == proposal['candidate_job']]
assert score_row['receipt_sha256'] == sha(score_path) and score_row['score'] == 58.33
assert score['job'] == binding['job'] == proposal['candidate_job'] == 'v27lb-g1d-c720-public-01'
reference = root / proposal['file']
assert sha(reference) == sha(root / binding['file']) == score['sha256'] == intake['public_sha256'] == proposal['sha256']
assert score['submission_confirmed'] and score['public_score'] == score['value'] == 58.33
assert binding['kit_validation']['samples'] == 634 and binding['kit_validation']['kit_validation_exit'] == 0
assert score['spec'] == binding['spec'] and score['checkpoint'] == proposal['checkpoint']
assert score['checkpoint']['prefix'] == 'fit/checkpoints/c00000720'
assert score['controller_commit'] == binding['source_commit'] == '453ae9f1f3cafd4485cefbbfa2f75db458786f77'
source = BASE / 'qualification-v279/source'
release, config = load(source / 'release.json'), load(source / 'config/controller.json')
assert config['flags'] == {'recover_empty_search': True, 'date_table': True, 'untranslated_fallback': False}
assert all(score['spec']['controller'][k] == v for k, v in config['flags'].items())
assert score['spec']['controller']['max_recovery_calls'] == config['max_recovery_calls'] == 3
assert release['reference_public_sha256'] == sha(reference) and release['controller_commit'] == score['controller_commit']
assert release['source_sha256']['config/controller.json'] == sha(source / 'config/controller.json')
assert score['timeouts_at_50s'] == binding['counters']['timeouts_at_50s'] == intake['timeouts50'] == 0
assert score['T4_samples_over_27_5s'] == binding['counters']['samples_over_27_5s_on_t4'] == intake['t4_slow'] == 62
reported = root / score['user_report_copy']
assert sha(reported) == score['user_report_sha256']
handoff = root / score['handoff_receipt']
assert sha(handoff) == score['handoff_sha256']
collection = root / '.worktrees/lb/work/v27lb/measurements/v27lb-g1d-c720-public-01/attempt02/collected/collection.json'
assert sha(collection) == binding['collection_sha256']
paths = [intake_path, snapshot, binding_path, score_path, score_check_path, reference, root / binding['file'],
         source / 'release.json', source / 'config/controller.json', reported, handoff, collection]
report = {'time': datetime.now().astimezone().isoformat(), 'verdict': 'GO', 'separate_checker': True,
    'scope': 'c720 Docker scored-reference binding only; user score and prior independent B evidence rehashed. No new public measurement or submission.',
    'rows': [{'job': proposal['candidate_job'], 'sha256': sha(reference), 'user_reported_score': 58.33,
              'controller_commit': score['controller_commit'], 'flags': config['flags'], 'max_recovery_calls': 3,
              'counts': {'timeouts_at_50s': 0, 'samples_over_27_5s_on_t4': 62}}],
    'evidence': {str(p.relative_to(root)): sha(p) for p in paths},
    'public_files_modified': False, 'portal_independently_verified': False, 'image_approved': False}
with target.open('x') as handle:
    json.dump(report, handle, indent=2)
print(json.dumps({'verdict': 'GO', 'reference_score': 58.33, 'files_rehashed': len(report['evidence']), 'image_approved': False}))
