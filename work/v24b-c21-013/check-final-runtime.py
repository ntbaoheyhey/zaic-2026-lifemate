"""Bind offline dependency and architecture checks to the final image ID."""
import json
import subprocess
from pathlib import Path

from kaggle_common import atomic_json, load, now, sha


root = Path('outputs/release/v24-solution1-c21-013')
target = root / 'final-runtime-validation.json'
assert not target.exists(), 'Preserve the existing final runtime receipt'
built = load(root / 'image-receipt.json')
assert sha(root / 'context/release.json') == built['release_sha256']
assert load(root / 'context/release.json')['status'] == 'sealed'
image = json.loads(subprocess.check_output(
    ['docker', 'image', 'inspect', built['image_id']], text=True))[0]
assert image['Id'] == built['image_id']
assert image['Architecture'] == 'amd64' and image['Os'] == 'linux'
environment = dict(item.split('=', 1) for item in image['Config']['Env'])
for name in ['HF_HUB_OFFLINE', 'TRANSFORMERS_OFFLINE']:
    assert environment[name] == '1'
assert image['Config']['Cmd'] == ['bash', '/code/predict.sh']
probe = '''import importlib.metadata as m,json,pathlib,torch
assert pathlib.Path('/code/predict.sh').is_file()
assert pathlib.Path('/code/predict_notebook.ipynb').is_file()
assert pathlib.Path('/code/start_jupyter.sh').is_file()
print(json.dumps({'torch':torch.__version__,'cuda':torch.version.cuda,
 'cuda_arch_flags':torch._C._cuda_getArchFlags(),
 **{name:m.version(name) for name in ['transformers','jupyterlab','ipykernel']}}))
'''
command = ['docker', 'run', '--rm', '--platform', 'linux/amd64',
           '--network', 'none', built['image_id'], 'python', '-c', probe]
run = subprocess.run(command, text=True, capture_output=True, timeout=180, check=True)
(root / 'final-runtime-validation.log').write_text(run.stdout + run.stderr)
observed = json.loads(run.stdout.splitlines()[-1])
assert observed == load(root / 'runtime-cache-validation.json')['observed']
assert 'sm_120' in observed['cuda_arch_flags'].split()
assert tuple(map(int, observed['cuda'].split('.')[:2])) <= (13, 2)
record = {'time': now().isoformat(), 'status': 'PASS',
          'image_id': built['image_id'], 'release_sha256': built['release_sha256'],
          'platform': 'linux/amd64', 'network': 'none', 'observed': observed,
          'model_inference': False, 'final_image': True,
          'gpu_execution_measured': False,
          'log_sha256': sha(root / 'final-runtime-validation.log')}
atomic_json(target, record)
print(json.dumps(record), flush=True)
