"""Independently bind the S3 export notebook to raw scored G1d source and weights."""
import ast
import base64
import hashlib
import json
import sys
import zlib
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(root / 'scripts'), str(root / '.worktrees/ship/scripts'), str(root / 'src')]
from v20_g1_evaluate import verify_files
from v24_release_prepare import restore
from v26a_public_results import public_evidence

def load(path):
    return json.loads(path.read_text())
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

work = root / 'outputs/release/v27-s3/weights-preparation-r02'
pre = load(work / 'preflight.json')
plan = load(work / 'plan.local.json')
source = load(work / 'source/release.json')
public, public_pre, measured_spec, collected = public_evidence(root, 'v26a-g1d-first-public-01', g1=True)
assert plan['spec'] == measured_spec and measured_spec['alpha'] == 1 and 'soup' not in measured_spec
assert measured_spec['adapter_sha256']['adapter_model.safetensors'] == '2d06a9d78c51b5178cb9eecb2d35ce4a670cca7383cb6bb5d43123e17b2c26c5'
assert pre['public_sha256'] == sha(root / 'work/v27/public/v26a-g1d-first-public-01/public.jsonl')
assert source['reference_public_sha256'] == pre['public_sha256']
assert source['status'] == 'source-only' and 'models' not in source
assert plan['training'] is False and plan['mode'] == 'merge'
assert plan['hard_wall_seconds'] == 3600 and plan['physical_gpu_hour_cap'] == 2
assert plan['model'] == public['model']
assert plan['asr']['files_sha256'] == measured_spec['asr_sha256']
assert sha(work / 'notebook.ipynb') == pre['notebook_sha256'] and sha(work / 'plan.local.json') == pre['plan_sha256']
assert sha(work / 'source/release.json') == pre['source_release_sha256']
base = root / 'outputs/release/v27-s1b/context'
baseline = load(base / 'release.json')
for name, pin in source['source_sha256'].items():
    assert baseline['source_sha256'][name] == pin == sha(work / 'source' / name) == sha(base / name)
    assert not name.startswith(('training_code/', 'qualification/'))
recipe = (work / 'source/Dockerfile').read_text()
assert 'WORKDIR /code' in recipe and 'ln -s /opt/lifemate /code' not in recipe
assert source['packages'] == baseline['packages'] and source['source_commit'] == baseline['source_commit']
nb = load(work / 'notebook.ipynb')
code = ''.join(nb['cells'][0]['source'])
compile(code, '<S3-export>', 'exec')
tree = ast.parse(code)
assignments = {n.targets[0].id: n.value for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)}
assert ast.literal_eval(assignments['plan']) == plan
packed_payload = ast.literal_eval(assignments['payload'].args[0].args[0].args[0])
payload = json.loads(zlib.decompress(base64.b64decode(packed_payload)))
assert payload['release'].encode() == (work / 'source/release.json').read_bytes()
packed = root / '.worktrees/ship/kaggle/jobs/v23b-f5-c1646-wpm-all-public-01/input/p0-plan.zlib'
assert sha(packed) == payload['baseline_plan_sha256']
destination = root / 'work/v27/checker/s3-weights-roundtrip'
assert not destination.exists()
restored = restore(payload, packed, destination)
assert restored == source
verify_files(destination, source['source_sha256'])
# The same merge helpers were already checked for S1 -> F4 export. Recheck their
# raw byte identities against that retained comparison and today's measured G1d.
prior = load(root / '.worktrees/ship/work/v26b/f4-weights-preparation/preflight.json')['merge_helper_comparison']
helper_pins = {}
for name in prior:
    measured = base64.b64decode(public['files'][name], validate=True)
    measured_pin = hashlib.sha256(measured).hexdigest()
    packaged_pin = sha(destination / 'package' / name)
    assert measured_pin == public['pins'][name] == prior[name]['scored_sha256']
    assert packaged_pin == prior[name]['packaged_sha256']
    assert prior[name].get('byte_identical') or (name == 'scripts/v20_g1_evaluate.py' and prior[name]['plain_adapter_AST_equal'])
    helper_pins[name] = {'measured': measured_pin, 'packaged': packaged_pin}
claim = next(c for c in load(root / 'outputs/handoff/kaggle-claims.json')['claims'] if c['job'] == measured_spec['job'])
assert claim['status'] == 'done' and claim['notebook_version'] == 1 and pre['kernels'] == [claim['kernel_slug']]
target = root / 'outputs/handoff/v22/C/v27C-S3-weight-export-plan.json'
assert not target.exists()
report = {'time': datetime.now().astimezone().isoformat(), 'verdict': 'GO', 'job': plan['job'],
    'scope': 'One-hour private G1d-first inference export only; no final controller, parity or delivery approval.',
    'notebook_sha256': sha(work / 'notebook.ipynb'), 'plan_sha256': sha(work / 'plan.local.json'),
    'source_release_sha256': sha(work / 'source/release.json'), 'preflight_sha256': sha(work / 'preflight.json'),
    'public_sha256': pre['public_sha256'], 'source_files_rehashed': len(source['source_sha256']),
    'adapter_sha256': measured_spec['adapter_sha256'], 'raw_collection_sha256': sha(collected / 'collection.json'),
    'helper_pins': helper_pins, 'source_roundtrip': 'PASS', 'real_code_recipe': True,
    'new_data_upload': False, 'training': False, 'producer_metrics_reused': False}
target.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({'job': plan['job'], 'verdict': 'GO', 'source_files_rehashed': report['source_files_rehashed']}))
