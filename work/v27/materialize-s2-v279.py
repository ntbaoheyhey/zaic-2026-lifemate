"""Materialize the frozen S2 qualification with checked F4 provenance and hardlinks."""
import copy
import hashlib
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path[:0] = [str(repo / '.worktrees/ship/scripts'), str(repo / '.worktrees/ship/src')]
from lifemate.run_io import atomic_json
from v20_g1_evaluate import verify_files
from v22_release_reproduction import verify
from v24_release_collect import verify_model

load = lambda p: json.loads(Path(p).read_text())
def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

root = repo / 'outputs/release/v26-s2-pre'
context = root / 'context-v279'
source = root / 'qualification-preparation-v278/source'
export = root / 'weights-export-context'
dossier = root / 'f4-dossier-attachment'
bus = repo / 'outputs/handoff/v22'
review_path = bus / 'C/v26-f4-dossier-attachment-review.json'
review = load(review_path)
intake = load(root / 'f4-dossier-C-go-intake.json')
assert review['status'] == 'GO_EXACT_SOURCE_PREPARATION_ATTACHMENT_ONLY'
assert sha(review_path) == intake['C_report_sha256']
assert sha(dossier / 'release.json') == review['context_release_sha256'] == intake['context_release_sha256']
assert sha(dossier / 'training_code/reproduction.json') == review['descriptor_sha256']
attachment = load(dossier / 'release.json')
verify_files(dossier, attachment['source_sha256'])
descriptor = verify(dossier, attachment)
assert descriptor['complete_attachable'] and len(descriptor['stages']) == 12
exported = load(export / 'release.json')
assert sha(export / 'release.json') == 'acc50b85529feff6f6eb59546c400f058b15b44555e73ee949cf2d4917fd97c0'
qualified = load(source / 'release.json')
assert qualified['status'] == 'qualification' and qualified['source_commit'] == 'f616445c4b17ac671406813d2f2d62c985e3b3f4'
assert qualified['models'] == exported['models'] == attachment['models']
verify_files(source, qualified['source_sha256'])
for name, model in qualified['models'].items():
    verify_model(export / 'package/models' / name, model)
assert shutil.disk_usage(repo).free / 2**30 >= 95
assert not context.exists() and not (root / 'materialization-v279.json').exists(), 'Preserve prior attempts'
training_pins = {name: pin for name, pin in attachment['source_sha256'].items() if name.startswith('training_code/')}
assert len(training_pins) == 1262
release = copy.deepcopy(qualified)
release['source_sha256'] = {name: pin for name, pin in qualified['source_sha256'].items() if not name.startswith('training_code/')}
release['source_sha256'].update(training_pins)
release['training_reproduction'] = copy.deepcopy(attachment['training_reproduction'])
context.mkdir()
for name, pin in release['source_sha256'].items():
    original = (dossier if name.startswith('training_code/') else source) / name
    target = context / name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(original, target)
    assert sha(target) == pin
atomic_json(context / 'release.json', release)
for component, model in release['models'].items():
    for name in model['files_sha256']:
        original = export / 'package/models' / component / name
        target = context / 'package/models' / component / name
        target.parent.mkdir(parents=True, exist_ok=True)
        os.link(original, target)
        assert target.stat().st_ino == original.stat().st_ino
verify_files(context, release['source_sha256'])
assert verify(context, release) == descriptor
for name, pin in review['legacy_receipt_aliases'].items():
    assert sha(context / 'training_code' / name) == sha(context / 'training_code' / pin['source']) == pin['sha256']
record = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
          'status': 'MATERIALIZED_QUALIFICATION_ONLY', 'context': str(context.relative_to(repo)),
          'source_commit': release['source_commit'], 'release_sha256': sha(context / 'release.json'),
          'qualified_release_sha256': sha(source / 'release.json'),
          'dossier_checker_sha256': sha(review_path), 'attached_training_files': len(training_pins),
          'source_files': len(release['source_sha256']), 'models_hardlinked': True,
          'model_loaded': False, 'inference_source_unchanged': True, 'sealed': False, 'uploadable': False,
          'free_gib': shutil.disk_usage(repo).free / 2**30}
atomic_json(root / 'materialization-v279.json', record)
print(json.dumps(record))
