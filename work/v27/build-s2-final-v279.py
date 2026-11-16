"""Build the sealed S2 from its CUDA base and verified corrected source."""
import hashlib
import json
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
out = root / 'outputs/release/v26-s2-pre'
context = out / 'context-v279'
target = out / 'final-build-v279'
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
review = load(root / 'outputs/handoff/v22/C/v27C-S2-seal-v279.json')
assert review['verdict'] == 'GO' and sha(context / 'release.json') == review['release_sha256']
assert load(context / 'release.json')['status'] == 'sealed'
assert shutil.disk_usage(root).free / 2**30 >= 95
s3_review = load(root / 'outputs/handoff/v22/C/v27C-S3-seal-v278.json')
s3_built = load(root / 'outputs/release/v27-s3/final-build-v278/image.json')
assert s3_review['verdict'] == 'GO' and s3_built['sealed']
assert s3_built['release_sha256'] == s3_review['release_sha256']
assert not (root / 'outputs/handoff/mac-model.lockdir').exists()
assert not subprocess.check_output(['docker', 'ps', '-q']).strip(), 'Require idle Docker VM'
assert datetime.now().astimezone().isoformat() < '2026-11-16T22:00:00+07:00'
assert not target.exists(), 'Reconcile any existing build; never blindly retry'
runtime = 'lifemate-runtime:v21-qwen3-2507'
base = json.loads(subprocess.check_output(['docker', 'image', 'inspect', runtime]))[0]
assert base['Id'] == 'sha256:57026284cce1d65140fb02e8bbf617a11bfd592c7031fc90244e9768f0ffca64'
assert (base['Os'], base['Architecture']) == ('linux', 'amd64')
target.mkdir()
def record(name, value):
    value = {'time': datetime.now().astimezone().isoformat(), **value}
    (target / name).write_text(json.dumps(value, indent=2) + '\n')
    print(json.dumps(value), flush=True)
tag = 'lifemate:v27-s2pre-vk2-final'
started = time.monotonic()
record('plan.json', {'status': 'BUILDING_SEALED_S2',
    'source_commit': review['source_commit'], 'release_sha256': review['release_sha256'],
    'runtime_image_id': base['Id'], 'image_tag': tag,
    'seal_checker_sha256': sha(root / 'outputs/handoff/v22/C/v27C-S2-seal-v279.json'),
    'free_gib_before_build': shutil.disk_usage(root).free / 2**30, 'uploadable': False})
with (target / 'build.log').open('x') as log:
    subprocess.run(['docker', 'build', '--platform', 'linux/amd64', '--pull=false',
                    '--build-arg', 'RUNTIME_IMAGE=' + runtime, '--tag', tag, str(context)],
                   cwd=root, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=10800)
image = json.loads(subprocess.check_output(['docker', 'image', 'inspect', tag]))[0]
assert (image['Os'], image['Architecture']) == ('linux', 'amd64')
assert image['Config'].get('Entrypoint') in (None, []) and image['Config']['Cmd'] == ['bash', '/code/predict.sh']
assert image['RootFS']['Layers'][:len(base['RootFS']['Layers'])] == base['RootFS']['Layers']
subprocess.run(['docker', 'run', '--rm', '--network', 'none', '--platform', 'linux/amd64',
                '--entrypoint', 'sh', image['Id'], '-c',
                'test -d /code && test ! -L /code && test -f /code/predict.sh && test ! -L /code/predict.sh && test -f /code/predict_notebook.ipynb && test -f /code/start_jupyter.sh && test -f /code/training_code/README.md'],
               check=True, timeout=120)
record('image.json', {'status': 'SEALED_IMAGE_BUILT_K1_PASS', 'image_id': image['Id'],
    'image_tag': tag, 'release_sha256': review['release_sha256'], 'source_commit': review['source_commit'],
    'elapsed_seconds': time.monotonic() - started, 'free_gib': shutil.disk_usage(root).free / 2**30,
    'sealed': True, 'production_K5_pass': False, 'uploadable': False})
record('K1.json', {'verdict': 'PASS', 'image_id': image['Id'],
    'real_code_directory': True, 'required_regular_files': True,
    'platform': 'linux/amd64', 'Cmd': image['Config']['Cmd'], 'Entrypoint': image['Config'].get('Entrypoint')})
