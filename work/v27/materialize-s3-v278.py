"""Assemble corrected S3 source and checked provenance with immutable model links."""
import hashlib
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / '.worktrees/ship/scripts'), str(root / '.worktrees/ship/src')]
from lifemate.run_io import atomic_json
from v20_g1_evaluate import verify_files
from v22_release_reproduction import attach, verify
from v24_release_collect import verify_model

load = lambda p: json.loads(Path(p).read_text())
def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

out = root / 'outputs/release/v27-s3'
context = out / 'context-v278'
source = out / 'qualification-preparation-v278/source'
export = out / 'weights-export-context'
bus = root / 'outputs/handoff/v22'
review = load(bus / 'C/v27C-G1d-dossier.json')
assert review['verdict'] == 'GO'
dossier = root / review['attachment_directory']
assert sha(dossier / 'manifest.json') == review['manifest_sha256']
for name, pin in load(dossier / 'manifest.json')['files_sha256'].items():
    assert sha(dossier / name) == pin
d = load(dossier / 'reproduction.json')
assert d['complete_attachable'] and sha(dossier / 'reproduction.json') == review['descriptor_sha256']
release = load(source / 'release.json')
assert release['status'] == 'qualification'
assert release['source_commit'] == 'f616445c4b17ac671406813d2f2d62c985e3b3f4'
assert release['models'] == load(export / 'release.json')['models']
assert sha(export / 'release.json') == review['export_release_sha256']
verify_files(source, release['source_sha256'])
for model, record in release['models'].items():
    verify_model(export / 'package/models' / model, record)
assert shutil.disk_usage(root).free / 2**30 >= 95
assert not context.exists(), 'Never replace an existing context'
context.mkdir()
for name in release['source_sha256']:
    target = context / name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source / name, target)
atomic_json(context / 'release.json', release)
attach(context, dossier, d)
release = load(context / 'release.json')
for item in dossier.rglob('*'):
    if item.is_file():
        rel = Path('training_code') / item.relative_to(dossier)
        target = context / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(item, target)
        release['source_sha256'][str(rel)] = sha(target)
atomic_json(context / 'release.json', release)
assert verify(context, release) == d
for model, record in release['models'].items():
    for name, pin in record['files_sha256'].items():
        original = export / 'package/models' / model / name
        target = context / 'package/models' / model / name
        target.parent.mkdir(parents=True, exist_ok=True)
        os.link(original, target)
        assert target.stat().st_ino == original.stat().st_ino
for name in ('qualification',):
    (context / name).mkdir(exist_ok=True)
verify_files(context, release['source_sha256'])
assert {k: v for k, v in release['source_sha256'].items() if not k.startswith('training_code/')} == {
    k: v for k, v in load(source / 'release.json')['source_sha256'].items() if not k.startswith('training_code/')}
record = {'time': datetime.now().astimezone().isoformat(), 'status': 'MATERIALIZED_QUALIFICATION_ONLY',
    'source_commit': release['source_commit'], 'release_sha256': sha(context / 'release.json'),
    'qualified_release_sha256': sha(source / 'release.json'), 'dossier_checker_sha256': sha(bus / 'C/v27C-G1d-dossier.json'),
    'source_files': len(release['source_sha256']), 'models_hardlinked': True,
    'no_inference_source_changes': True, 'sealed': False, 'uploadable': False,
    'free_gib': shutil.disk_usage(root).free / 2**30}
atomic_json(out / 'materialization-v278.json', record)
print(json.dumps(record))
