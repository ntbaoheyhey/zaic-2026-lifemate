"""Build the prepared provisional config image after the B22 base is verified."""
import fcntl
import json
import shutil
import subprocess
from pathlib import Path

from kaggle_common import atomic_json, load, locked, now, sha

root = Path('outputs/release/v26-s2-pre')
work = root / 'rehearsal/controller-config-real-code'
with (work / 'build.lock').open('a') as handle:
    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    assert not (work / 'image-receipt.json').exists()
    assert not (work / 'build.log').exists(), 'Preserve failed build evidence'
    assert now().isoformat() < '2026-11-16T20:30:00+07:00'
    assert shutil.disk_usage(root).free / 2**30 >= 95
    source = load(work / 'source-receipt.json')
    assert sha(work / 'context/release.json') == source['release_sha256']
    base = load(root / 'rehearsal/b22-real-code-s1-to-f4/result.json')
    assert base['status'] == 'B22_REHEARSAL_ARCHIVE_VERIFIED'
    inspect = lambda ref: json.loads(subprocess.check_output(['docker', 'image', 'inspect', ref], text=True))[0]
    inherited = inspect('lifemate-runtime:v21-qwen3-2507')
    assert inherited['Id'] == 'sha256:57026284cce1d65140fb02e8bbf617a11bfd592c7031fc90244e9768f0ffca64'
    assert (work / 'context/package/models/llm/config.json').is_file(), 'Stage verified weights before building the complete CUDA-based image'
    tag = 'lifemate:v27-provisional-config-real-code'
    with (work / 'build.log').open('x') as log:
        subprocess.run(['docker', 'build', '--pull=false', '--build-arg', 'RUNTIME_IMAGE=lifemate-runtime:v21-qwen3-2507',
            '--platform', 'linux/amd64', '-f', str(work / 'Dockerfile.overlay'),
            '--tag', tag, str(work / 'context')], stdout=log, stderr=subprocess.STDOUT, check=True)
    image = inspect(tag)
    assert image['RootFS']['Layers'][:len(inherited['RootFS']['Layers'])] == inherited['RootFS']['Layers']
    assert image['Architecture'] == 'amd64' and image['Os'] == 'linux'
    assert image['Config']['Cmd'] == ['bash', '/code/predict.sh']
    assert image['Config'].get('Entrypoint') in (None, [])
    probe = Path('work/v26b/probe-config-image.py').resolve()
    with (work / 'probe.log').open('x') as log:
        subprocess.run(['docker', 'run', '--rm', '--network', 'none', '--platform', 'linux/amd64',
            '--mount', 'type=bind,source=' + str(probe) + ',target=/tmp/probe.py,readonly',
            '--entrypoint', 'python', image['Id'], '/tmp/probe.py'],
            stdout=log, stderr=subprocess.STDOUT, check=True, timeout=300)
    result = json.loads((work / 'probe.log').read_text())
    assert result['status'] == 'PASS'
    expected = load('outputs/release/v24-solution1-c21-013/final-runtime-validation.json')['observed']
    assert result['runtime'] == expected
    receipt = {'time': now().isoformat(), 'status': 'PROVISIONAL_CONFIG_IMAGE_SYNTHETIC_PASS',
        'image_tag': tag, 'image_id': image['Id'], 'base_image_id': inherited['Id'],
        'release_sha256': source['release_sha256'], 'source_commit': source['source_commit'],
        'probe': result, 'probe_log_sha256': sha(work / 'probe.log'),
        'build_log_sha256': sha(work / 'build.log'), 'probe_script_sha256': sha(probe),
        'config_sha256': source['config_sha256'], 'free_gib': shutil.disk_usage(root).free / 2**30,
        'D_final_source': False, 'GPU_proofs': False, 'CPU_model_smoke': False,
        'production_seal': False, 'C_GO': False, 'uploadable': False}
    atomic_json(work / 'image-receipt.json', receipt)
    for name in ['B2C', 'B2D']:
        path = Path('outputs/handoff/v22') / (name + '.json')
        with locked(path):
            doc = load(path)
            doc['v261_controller_config_image'] = receipt
            doc['updated_at'] = receipt['time']
            atomic_json(path, doc)
    print(json.dumps(receipt))
