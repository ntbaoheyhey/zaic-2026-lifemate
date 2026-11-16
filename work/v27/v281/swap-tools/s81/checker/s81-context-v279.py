"""Independently reconstruct s81 context and rehash every cloned model file."""
import sys as _route_sys
from pathlib import Path as _RoutePath
_route_root = _RoutePath(__file__).resolve().parents[6]
_route_sys.path[:0] = [str(_route_root / p) for p in ('work/v27/v281/swap-tools/s81', 'work/v27/v281', 'work/v27', 'work/v27/checker', '.worktrees/ship/scripts', '.worktrees/ship/src')]
import copy
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[6]
sys.dont_write_bytecode = True
sys.path.insert(0, str(root / 'work/v27'))
from s81_export_contract_v279 import BASE, BUS, LOCAL, load, sha
from v22_release_reproduction import verify
from v24_release_collect import verify_model

sys.path.insert(0, str(Path.home() / '.codex/worktrees/c-asr/zaic/work/c-analysis'))
from v26_f4_validate import support_references

target = BUS / 'C/v27C-s81-context-v279.json'
assert not target.exists()
context = BASE / 'context-v279'
source = root / 'work/v27/v281/qualification/s81/source'
dossier = root / 'work/v27/v281/dossiers/s81/checked'
review_path = BUS / 'C/v27C-s81-dossier-v281.json'
review = load(review_path)
weights = load(BUS / 'C/v27C-s81-local-weights-v279.json')
assert review['verdict'] == weights['verdict'] == 'GO'
assert review['separate_checker'] and weights['separate_checker']
assert sha(dossier / 'manifest.json') == review['manifest_sha256']
assert sha(dossier / 'reproduction.json') == review['descriptor_sha256']
for name, pin in load(dossier / 'manifest.json')['files_sha256'].items():
    assert sha(dossier / name) == pin
qualification, actual = load(source / 'release.json'), load(context / 'release.json')
assert qualification['status'] == actual['status'] == 'qualification'
assert actual['models'] == qualification['models'] == weights['models']
assert actual['source_commit'] == 'f616445c4b17ac671406813d2f2d62c985e3b3f4'
inference_pins = {n: p for n, p in qualification['source_sha256'].items() if not n.startswith('training_code/')}
manifest = load(dossier / 'manifest.json')['files_sha256']
training_pins = {'training_code/' + n: p for n, p in manifest.items() if n.startswith(('stages/', 'receipts/')) or n in ('reproduction.json', 'README.md')}
expected = copy.deepcopy(qualification)
expected['source_sha256'] = {**inference_pins, **training_pins}
descriptor = load(dossier / 'reproduction.json')
expected['training_reproduction'] = {'path': 'training_code/reproduction.json', 'sha256': review['descriptor_sha256'], 'stages': [s['id'] for s in descriptor['stages']]}
assert expected == actual
for name, pin in expected['source_sha256'].items():
    original = dossier / name.removeprefix('training_code/') if name.startswith('training_code/') else source / name
    assert sha(context / name) == sha(original) == pin
assert verify(context, actual) == descriptor and descriptor['complete_attachable']
assert len(descriptor['stages']) == 14
refs = support_references(context / 'training_code')
assert all((context / 'training_code' / name).is_file() for name in refs)
expected_files = set(actual['source_sha256']) | {'release.json'}
model_bytes = 0
model_files = 0
for component, model in actual['models'].items():
    verify_model(context / 'package/models' / component, model)
    for name, pin in model['files_sha256'].items():
        relative = Path('package/models') / component / name
        path, original = context / relative, LOCAL / 'release' / relative
        assert path.is_file() and not path.is_symlink() and sha(path) == sha(original) == pin
        assert path.stat().st_size == model['files_bytes'][name]
        assert path.stat().st_nlink == 1 and path.stat().st_ino != original.stat().st_ino
        model_bytes += path.stat().st_size
        model_files += 1
        expected_files.add(str(relative))
assert expected_files == {str(p.relative_to(context)) for p in context.rglob('*') if p.is_file()}
assert not any(p.is_symlink() for p in context.rglob('*'))
config = load(context / 'config/controller.json')
assert config['max_recovery_calls'] == 3
assert config['flags'] == {'recover_empty_search': True, 'date_table': True, 'untranslated_fallback': False}
vk2 = load(BUS / 'C/v27C-VK2-source.json')
assert vk2['verdict'] == 'GO'
for name, pin in vk2['source_sha256'].items():
    if not name.startswith('tests/'):
        assert sha(context / 'package' / name) == pin
report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'verdict': 'GO',
    'scope': 's81 qualification context and 14-stage provenance only; full parity, seal, build, K1-K5/K5b and C4 remain required.',
    'source_commit': actual['source_commit'], 'release_sha256': sha(context / 'release.json'),
    'qualified_release_sha256': sha(source / 'release.json'), 'dossier_checker_sha256': sha(review_path),
    'descriptor_sha256': review['descriptor_sha256'], 'source_files': len(actual['source_sha256']),
    'inference_files_unchanged': len(inference_pins), 'training_files': len(training_pins),
    'stages': 14, 'nested_references_verified': len(refs), 'model_files_rehashed': model_files,
    'model_bytes_rehashed': model_bytes, 'models_native_cloned': True,
    'separate_checker': True, 'producer_metrics_read': False, 'model_loaded': False,
    'image_approved': False, 'sealed': False}
with target.open('x') as handle:
    json.dump(report, handle, indent=2)
print(json.dumps(report))
