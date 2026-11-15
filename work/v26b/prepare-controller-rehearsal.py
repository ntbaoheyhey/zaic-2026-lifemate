"""Stage provisional config-driven source without a D-freeze or GPU claim."""
import copy
import json
import shutil
import subprocess
from pathlib import Path

from kaggle_common import atomic_json, load, locked, now, sha
from v20_g1_evaluate import verify_files
from v22_release_prepare import dockerfile_recipe
from v22_release_reproduction import verify
from v26_release_config import FLAGS, configuration, runtime_selection
from v26_release_stage import stage_config
from v26_release_weights import bind_export

root = Path('outputs/release/v26-s2-pre')
work = root / 'rehearsal/controller-config-real-code'
assert not work.exists(), 'Preserve prepared source'
work.mkdir()
export = root / 'weights-export-context'
dossier = root / 'f4-dossier-attachment'
original = load(export / 'release.json')
attached = load(dossier / 'release.json')
commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
assert commit, 'Require a committed source'
subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--', 'src', 'scripts'], check=True)
base = work / 'source-base'
base.mkdir()
release = copy.deepcopy(original)
release.pop('models')
release.update(status='source-only', source_commit=commit,
               controller_frozen=False, provisional_D_commit='453ae9f1f3cafd4485cefbbfa2f75db458786f77')
release['source_sha256'] = {}
for name in original['source_sha256']:
    if name.startswith(('package/scripts/', 'package/src/', 'training_code/', 'qualification/')):
        continue
    target = base / name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(export / name, target)
    release['source_sha256'][name] = sha(target)
names = subprocess.check_output(['git', 'ls-files', 'scripts/*.py', 'src/*.py'], text=True).splitlines()
for name in names:
    target = base / 'package' / name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(name, target)
    release['source_sha256']['package/' + name] = sha(target)
(base / 'Dockerfile').write_text(dockerfile_recipe())
release['source_sha256']['Dockerfile'] = sha(base / 'Dockerfile')
release['controller'] = load('outputs/release/v24-solution1-c21-013/context/release.json')['controller']
reference = load(root / 'cn4-reference-intake.json')
release['reference_public_sha256'] = reference['sha256']
release['reference_status'] = 'provisional-CN4-recovery-only-not-D-final-freeze'
atomic_json(base / 'release.json', release)
config = configuration(reference['flags'], max_recovery_calls=reference['max_recovery_calls'])
assert config['flags'] == {name: name == 'recover_empty_search' for name in FLAGS}
context = work / 'context'
release = stage_config(base, context, config)
for name, pin in attached['source_sha256'].items():
    if name.startswith('training_code/'):
        target = context / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(dossier / name, target)
        release['source_sha256'][name] = pin
release['training_reproduction'] = attached['training_reproduction']
release = bind_export(release, original, sha(export / 'release.json'))
atomic_json(context / 'release.json', release)
verify_files(context, release['source_sha256'])
verify(context, release)
selected = runtime_selection(context, release, require_models=False)
assert selected['controller']['recover_empty_search'] is True
assert (selected['controller']['timeout'], selected['controller']['soft_deadline_seconds']) == (30, 27)
recipe = work / 'Dockerfile.overlay'
recipe.write_text((context / 'Dockerfile').read_text())
logs = ['controller-preparation-full.log', 'controller-preparation-ruff-r2.log',
        'controller-preparation-targeted-r3.log', 'controller-preparation-final-fixture.log']
receipt = {'time': now().isoformat(), 'status': 'PROVISIONAL_CONFIG_SOURCE_PREPARED',
    'source_commit': commit, 'D_initial_commit': release['provisional_D_commit'],
    'context': str(context), 'release_sha256': sha(context / 'release.json'),
    'source_files': len(release['source_sha256']), 'dossier_files': 1262,
    'controller_config': config, 'config_sha256': release['source_sha256']['config/controller.json'],
    'weight_export_sha256': sha(export / 'release.json'), 'weights_copied': False,
    'full_tests': 2187, 'skips': 48, 'targeted_tests': 76, 'ruff': 'PASS',
    'validation_logs_sha256': {str(Path('work/v26b') / n): sha(Path('work/v26b') / n) for n in logs},
    'controller_freeze': False, 'GPU_proofs': False, 'production_seal': False,
    'next': 'Build the small provisional config overlay after B22 base image is available; verify image payload and synthetic real release pipeline. Final source must be rebased on D actual freeze and requalified.',
    'review_request': 'C may independently rehearse this exact provisional source now; this cannot approve final D source or parity.'}
atomic_json(work / 'source-receipt.json', receipt)
atomic_json('outputs/handoff/v22/v26B-controller-preparation.json', receipt)
for name in ['B2C', 'B2D']:
    path = Path('outputs/handoff/v22') / (name + '.json')
    with locked(path):
        doc = load(path)
        doc['v261_controller_config_preparation'] = receipt
        doc['updated_at'] = receipt['time']
        atomic_json(path, doc)
with (root / 'STATE.md').open('a') as handle:
    handle.write('\n' + receipt['time'] + ': Provisional controller/config source at' + commit + ' passed2187 tests/48 skips,76 targeted tests and Ruff. Source and complete1262-file dossier prepared at' + str(context) + '; no weights duplicated. CN4 recovery-only config is a rehearsal example, not D defaults. B22 fixed-S1-controller fresh-download timer started10:27:17; sole local process PID704/session71873 owns rehearsal/b22.lock. No new GPU jobs or DONE.\n')
with locked(Path('outputs/handoff/v22/B-NOW.md')):
    path = Path('outputs/handoff/v22/B-NOW.md')
    lines = path.read_text().splitlines()
    lines[0] = receipt['time']
    lines[3] = 'Current action: B22 fresh download timer10:27:17; sole PID704/session71873 owns rehearsal/b22.lock; do not duplicate.'
    lines[8] = 'S1 protected; provisional config source0c557d3c full2187(skip48)/target76/RuffPASS; C rehearsal requested in B2C.'
    path.write_text('\n'.join(lines) + '\n')
print(json.dumps({k: receipt[k] for k in ['status', 'source_commit', 'source_files', 'release_sha256']}))
