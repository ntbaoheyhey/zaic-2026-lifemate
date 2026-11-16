"""Independently reconstruct S2 qualification context from pinned source and F4 dossier."""
import copy
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[3]
sys.dont_write_bytecode = True
sys.path[:0] = [str(repo / '.worktrees/ship/scripts'), str(repo / '.worktrees/ship/src')]
from v22_release_reproduction import verify

load = lambda p: json.loads(Path(p).read_text())
def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

root = repo / 'outputs/release/v26-s2-pre'
context, source, export, dossier = [root / name for name in (
    'context-v279', 'qualification-preparation-v278/source', 'weights-export-context', 'f4-dossier-attachment')]
bus = repo / 'outputs/handoff/v22'
target = bus / 'C/v27C-S2-context-v279.json'
assert not target.exists()
review_path = bus / 'C/v26-f4-dossier-attachment-review.json'
review = load(review_path)
intake = load(root / 'f4-dossier-intake.json')
assert review['status'] == 'GO_EXACT_SOURCE_PREPARATION_ATTACHMENT_ONLY'
assert sha(root / 'f4-dossier-intake.json') == review['B_intake_receipt_sha256']
assert sha(dossier / 'release.json') == review['context_release_sha256']
assert sha(dossier / 'training_code/reproduction.json') == review['descriptor_sha256']
qualification, attachment, actual, exported = [load(p / 'release.json') for p in (source, dossier, context, export)]
assert qualification['status'] == actual['status'] == 'qualification'
assert qualification['source_commit'] == actual['source_commit'] == 'f616445c4b17ac671406813d2f2d62c985e3b3f4'
expected = copy.deepcopy(qualification)
inference_pins = {name: pin for name, pin in qualification['source_sha256'].items() if not name.startswith('training_code/')}
training_pins = {name: pin for name, pin in attachment['source_sha256'].items() if name.startswith('training_code/')}
assert len(training_pins) == 1262
expected['source_sha256'] = {**inference_pins, **training_pins}
expected['training_reproduction'] = attachment['training_reproduction']
assert expected == actual
for name, pin in expected['source_sha256'].items():
    original = (dossier if name.startswith('training_code/') else source) / name
    assert sha(context / name) == sha(original) == pin
descriptor = verify(context, actual)
assert descriptor == load(dossier / 'training_code/reproduction.json') and descriptor['complete_attachable']
assert len(descriptor['stages']) == 12
for name, row in review['legacy_receipt_aliases'].items():
    assert sha(context / 'training_code' / name) == sha(context / 'training_code' / row['source']) == row['sha256']
references = intake['dossier_relative_references']
assert len(references) == 35 and all((context / 'training_code' / name).exists() for name in references)
assert actual['models'] == qualification['models'] == exported['models'] == attachment['models']
expected_files = set(actual['source_sha256']) | {'release.json'}
model_bytes, model_files = 0, 0
for component, model in actual['models'].items():
    for name, pin in model['files_sha256'].items():
        relative = Path('package/models') / component / name
        path = context / relative
        original = export / relative
        assert path.is_file() and not path.is_symlink() and sha(path) == pin
        assert path.stat().st_size == original.stat().st_size == model['files_bytes'][name]
        assert (path.stat().st_dev, path.stat().st_ino) == (original.stat().st_dev, original.stat().st_ino)
        model_bytes += path.stat().st_size
        model_files += 1
        expected_files.add(str(relative))
assert expected_files == {str(p.relative_to(context)) for p in context.rglob('*') if p.is_file()}
assert not any(p.is_symlink() for p in context.rglob('*'))
config = load(context / 'config/controller.json')
flags = config['flags']
assert flags['recover_empty_search'] and not flags['date_table'] and not flags['untranslated_fallback'] and config['max_recovery_calls'] == 3
vk2 = load(bus / 'C/v27C-VK2-source.json')
assert vk2['verdict'] == 'GO'
for name, pin in vk2['source_sha256'].items():
    if not name.startswith('tests/'):
        assert sha(context / 'package' / name) == pin
report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'verdict': 'GO',
          'scope': 'S2 materialized qualification context and checked F4 provenance only; full parity, seal, build, K1-K5/K5b and C4 remain required.',
          'source_commit': actual['source_commit'], 'release_sha256': sha(context / 'release.json'),
          'qualified_release_sha256': sha(source / 'release.json'),
          'dossier_checker_sha256': sha(review_path), 'descriptor_sha256': sha(context / 'training_code/reproduction.json'),
          'source_files': len(expected['source_sha256']), 'inference_files_unchanged': len(inference_pins),
          'training_files_identical_to_checked_attachment': len(training_pins), 'stages': 12,
          'nested_references_verified': len(references), 'legacy_aliases_verified': 4,
          'model_files_rehashed': model_files, 'model_bytes_rehashed': model_bytes, 'models_hardlinked': True,
          'separate_checker': True, 'producer_metrics_read': False, 'model_loaded': False,
          'source_changed': False, 'image_approved': False, 'sealed': False, 'script_sha256': sha(Path(__file__))}
with target.open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps(report))
