"""Warm the exact corrected S3 image layers while GPU parity is running."""
import hashlib
import json
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
out = root / 'outputs/release/v27-s3'
context = out / 'context-v278'
target = out / 'staging-build-v278'
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
review = load(root / 'outputs/handoff/v22/C/v27C-S3-context-v278.json')
assert review['verdict'] == 'GO' and sha(context / 'release.json') == review['release_sha256']
assert load(context / 'release.json')['status'] == 'qualification'
assert shutil.disk_usage(root).free / 2**30 >= 95
assert datetime.now().astimezone().isoformat() < '2026-11-16T20:30:00+07:00'
assert not target.exists(), 'Inspect and diagnose any previous build before retrying'
runtime = 'lifemate-runtime:v21-qwen3-2507'
base = json.loads(subprocess.check_output(['docker', 'image', 'inspect', runtime]))[0]
assert base['Id'] == 'sha256:57026284cce1d65140fb02e8bbf617a11bfd592c7031fc90244e9768f0ffca64'
assert (base['Os'], base['Architecture']) == ('linux', 'amd64')
target.mkdir()
def record(name, value):
    value = {'time': datetime.now().astimezone().isoformat(), **value}
    (target / name).write_text(json.dumps(value, indent=2) + chr(10))
    print(json.dumps(value), flush=True)
tag = 'lifemate:v27-s3-vk2-staging-not-for-submission'
started = time.monotonic()
record('plan.json', {'status': 'BUILDING_CORRECTED_SOURCE_STAGING_IMAGE',
    'source_commit': review['source_commit'], 'release_sha256': review['release_sha256'],
    'runtime_image_id': base['Id'], 'image_tag': tag,
    'source_checker_sha256': sha(root / 'outputs/handoff/v22/C/v27C-S3-context-v278.json'),
    'free_gib_before_build': shutil.disk_usage(root).free / 2**30,
    'seal_pending': True, 'production_K5_pending': True, 'uploadable': False,
    'purpose': 'Build immutable package/model layers now; after raw parity GO seal metadata and rebuild from the same CUDA base with cache, then run all production image checks.'})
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
                'test -d /code && test ! -L /code && test -f /code/predict.sh && test ! -L /code/predict.sh && test -f /code/package/scripts/ensure_submission.py && test -f /code/training_code/README.md'],
               check=True, timeout=120)
record('image.json', {'status': 'STAGING_IMAGE_BUILT_LAYOUT_PASS', 'image_id': image['Id'],
    'image_tag': tag, 'release_sha256': review['release_sha256'], 'source_commit': review['source_commit'],
    'elapsed_seconds': time.monotonic() - started, 'free_gib': shutil.disk_usage(root).free / 2**30,
    'sealed': False, 'production_K5_pass': False, 'uploadable': False})
