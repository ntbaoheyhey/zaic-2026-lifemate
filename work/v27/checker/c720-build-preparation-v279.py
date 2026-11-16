"""Check c720 context/ship preparation and exercise refusal without Docker calls."""
import copy
import json
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[3]
sys.dont_write_bytecode = True
sys.path.insert(0, str(root / 'work/v27'))
from c720_export_contract_v279 import BASE, BUS, load, sha
from v22_release_reproduction import attach, verify

target = BUS / 'C/v27C-c720-build-preparation-v279.json'
assert not target.exists()
work = root / 'work/v27'
record = load(work / 'c720-build-tools-v279.json')
for name, pin in {**record['sources_sha256'], **record['outputs_sha256']}.items():
    assert sha(work / name) == pin
source = BASE / 'qualification-v279/source'
dossier = BASE / 'dossier-checked-v279'
dossier_review = load(BUS / 'C/v27C-c720-dossier-v279.json')
assert dossier_review['verdict'] == 'GO' and dossier_review['separate_checker']
assert sha(dossier / 'manifest.json') == dossier_review['manifest_sha256']
pins = load(dossier / 'manifest.json')['files_sha256']
for name, pin in pins.items():
    assert sha(dossier / name) == pin
descriptor = load(dossier / 'reproduction.json')
release = load(source / 'release.json')
inference = {n: p for n, p in release['source_sha256'].items() if not n.startswith('training_code/')}
expected_training = {'training_code/' + n: p for n, p in pins.items() if n.startswith(('stages/', 'receipts/')) or n in ('reproduction.json', 'README.md')}
with tempfile.TemporaryDirectory(prefix='c720-context-fixture-', dir=work / 'checker') as temp:
    fixture = Path(temp)
    minimal = copy.deepcopy(release)
    minimal['source_sha256'] = inference
    (fixture / 'release.json').write_text(json.dumps(minimal, indent=2) + '\n')
    shutil.copytree(dossier / 'receipts', fixture / 'training_code/receipts')
    attach(fixture, dossier, descriptor)
    actual = load(fixture / 'release.json')
    assert actual['source_sha256'] == {**inference, **expected_training}
    assert verify(fixture, actual) == descriptor
    assert len(descriptor['stages']) == 14
    assert all(sha(fixture / name) == pin for name, pin in expected_training.items())
scripts = {name: (work / name).read_text() for name in record['outputs_sha256']}
scripts.update({name: (work / name).read_text() for name in ('materialize-c720-v279.py', 'checker/c720-context-v279.py')})
for name, code in scripts.items():
    assert 'v26-s2-pre' not in code and 'v27C-S2-' not in code and 'v27C-S3-' not in code
    assert 'v27-g1d-c720' in code or 'BASE' in code, name
seal = scripts['seal-c720-v279.py']
assert "reviews[0]['separate_checker']" in seal and "not reviews[0]['producer_metrics_read']" in seal
assert "review['verdict'] == 'GO' and review['timing_ship_gate_pass']" in seal
assert "qualification(release," in seal and "'date_table': True" in seal
assert "v27C-c720-context-v279.json" in seal
build = scripts['build-c720-v279.py']
for gate in ("'v27C-c720-seal-v279.json'", "free / 2**30 >= 95", "lock.mkdir()", "'2026-11-16T22:00:00+07:00'", "'lifemate-runtime:v21-qwen3-2507'", "'lifemate:v27-g1d-c720-vk2-final'"):
    # The seal path is part of a longer relative path in this implementation.
    assert gate.strip("'") in build, gate
assert build.index('if not review_path.exists()') < build.index("['docker',")
assert "sha256:57026284cce1d65140fb02e8bbf617a11bfd592c7031fc90244e9768f0ffca64" in build
assert "--entrypoint', 'sh'" in build and "test ! -L /code/predict.sh" in build
materialize = scripts['materialize-c720-v279.py']
assert materialize.index('if missing:') < materialize.index('lock.mkdir()')
assert 'native_clone(original, target)' in materialize and 'os.link(' not in materialize
assert 'verify_model(' in materialize and "st_nlink == 1" in materialize
assert "args.checker" in scripts['run-k5-c720-v279.py']
assert "('K5b', 'k5-private-public-mini')" in scripts['run-k5-c720-v279.py']
assert "and flags['date_table']" in scripts['checker/c720-static-v279.py']
assert "total<6_000_000_000" in scripts['checker/c720-static-v279.py']
assert not (BUS / 'C/v27C-c720-local-weights-v279.json').exists()
assert not (BASE / 'context-v279').exists() and not (BASE / 'seal-v279').exists() and not (BASE / 'final-build-v279').exists()
lock = root / 'outputs/handoff/mac-model.lockdir/owner.json'
lock_pin = sha(lock) if lock.exists() else None
logs = work / 'checker/c720-build-preparation-v279'
logs.mkdir()
refusals = []
for name in ('materialize-c720-v279.py', 'seal-c720-v279.py', 'build-c720-v279.py', 'checker/c720-static-v279.py'):
    result = subprocess.run([sys.executable, str(work / name), '--execute'], capture_output=True, text=True)
    assert result.returncode == 2, (name, result.stdout, result.stderr)
    reply = json.loads(result.stdout)
    assert reply['mutated'] is False
    (logs / (Path(name).stem + '.log')).write_text(result.stdout + result.stderr)
    refusals.append({'script': name, 'missing_prerequisites_rejected': True, 'status': reply['status']})
assert not (BASE / 'context-v279').exists() and not (BASE / 'seal-v279').exists() and not (BASE / 'final-build-v279').exists()
assert (sha(lock) if lock.exists() else None) == lock_pin
report = {'time': datetime.now().astimezone().isoformat(), 'verdict': 'GO', 'separate_checker': True,
    'scripts_sha256': {name: sha(work / name) for name in scripts}, 'actual_attachment_fixture': 'PASS',
    'training_files': len(expected_training), 'inference_files': len(inference), 'stages': 14,
    'missing_prerequisite_refusals': refusals, 'active_transfer_lock_unchanged': True,
    'scope': 'Prepared c720 clone context, seal, build, K5/K5b and static review only. No tensor/parity/image approval.',
    'model_loaded': False, 'image_approved': False}
target.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report))
