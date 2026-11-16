"""Independently decode Proof1 transport and bind its admitted scope."""
import ast
import base64
import hashlib
import json
import subprocess
import zlib
from datetime import datetime
from pathlib import Path

root = Path.cwd()
ship = root / '.worktrees/ship'
work = root / 'outputs/release/v26-s2-pre/proof1-pre-v27'
job = 'v27b-proof1-pre-p50-p0-01'
load = lambda p: json.loads(p.read_text())
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
nb_path = work / (job + '.ipynb')
nb = load(nb_path)
assert len(nb['cells']) == 1 and not nb['cells'][0]['outputs']
code = ''.join(nb['cells'][0]['source'])
tree = ast.parse(code)
assignments = {n.targets[0].id: n.value for n in tree.body
               if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)}
transport = ast.literal_eval(assignments['payload'].args[0].args[0].args[0])
payload = json.loads(zlib.decompress(base64.b64decode(transport, validate=True)))
plan = ast.literal_eval(assignments['plan'])
assert plan == load(work / (job + '.plan.json'))
assert (plan['mode'], plan['shard'], plan['seconds']) == ('p50', 0, 50)
assert plan['training'] is False and plan['hard_wall_seconds'] == 10800
assert plan['authorization'] == 'USER-APPROVED v26-B'
assert plan['preparation_only'] is False and plan['D_controller_freeze_required'] is False
assert plan['v27_authorization'] == 'codex-v27-single.md V1 Proof-1-pre'
packed = ship / 'kaggle/jobs/v23b-f5-c1646-wpm-all-public-01/input/p0-plan.zlib'
assert sha(packed) == payload['baseline_plan_sha256']
base = json.loads(zlib.decompress(packed.read_bytes()))
release = json.loads(payload['release'])
assert payload['release'].encode() == (work / 'proof1/release.json').read_bytes()
assert sha(work / 'proof1/release.json') == plan['qualified_release_sha256']
for name, pin in release['source_sha256'].items():
    assert not Path(name).is_absolute() and '..' not in Path(name).parts
    if name in payload['overrides']:
        raw = payload['overrides'][name].encode()
    else:
        key = name.removeprefix('package/')
        raw = base64.b64decode(base['files'][key], validate=True)
        assert hashlib.sha256(raw).hexdigest() == base['pins'][key]
    assert hashlib.sha256(raw).hexdigest() == pin
    assert raw == (work / 'proof1' / name).read_bytes()
    assert raw == (work / 'proof1-roundtrip' / name).read_bytes()
    if name.startswith(('package/src/', 'package/scripts/')):
        committed = subprocess.check_output(['git', 'show', plan['source_commit'] + ':' + name[8:]], cwd=ship)
        assert raw == committed, name
prior_path = root / 'outputs/kaggle/v24b-s1-merge-01/collected/release/release.json'
prior = load(prior_path)
assert plan['reused_model_release_sha256'] == release['weights_export_sha256'] == sha(prior_path)
assert release['models'] == prior['models']
assert release['checkpoint_spec_sha256'] == prior['checkpoint_spec_sha256']
cfg = load(work / 'proof1/config/controller.json')
assert not any(cfg['flags'].values()) and cfg['max_recovery_calls'] == 3
assert cfg['weights'] == {'llm': 'package/models/llm', 'asr': 'package/models/asr'}
rules = 'src/lifemate/grounding_controller.py'
assert (work / 'proof1/package' / rules).read_bytes() == subprocess.check_output(
    ['git', 'show', '453ae9f1f3cafd4485cefbbfa2f75db458786f77:' + rules], cwd=ship)
old_pre = load(ship / 'kaggle/jobs/v24b-s1-c21-013-paired-p0-01/cpu-preflight.json')
producer = load(work / 'receipt.json')
claim = next(c for c in load(root / 'outputs/handoff/kaggle-claims.json')['claims']
             if c['job'] == 'v24b-s1-merge-01')
assert producer['kernels'] == old_pre['kernels'] == [claim['kernel_slug']]
assert claim['status'] == 'done' and claim['notebook_version'] == 1
assert producer['datasets'] == old_pre['datasets']
assert 'Ran 2188 tests' in (ship / 'work/v27/requirements-copy-full.log').read_text()
assert 'OK (skipped=48)' in (ship / 'work/v27/requirements-copy-full.log').read_text()
assert (ship / 'work/v27/requirements-copy-ruff.log').read_text().strip() == 'All checks passed!'
report = {
    'time': datetime.now().astimezone().isoformat(), 'verdict': 'GO',
    'scope': 'Proof1-pre launch only; no all-off parity, freeze or delivery approval',
    'job': job, 'notebook_sha256': sha(nb_path),
    'plan_sha256': sha(work / (job + '.plan.json')),
    'source_release_sha256': sha(work / 'proof1/release.json'),
    'source_commit': plan['source_commit'], 'controller_rules_commit': plan['controller_commit'],
    'source_files_independently_decoded': len(release['source_sha256']),
    'full_transport_roundtrip_identical': True, 'models_identical_to_S1_export': True,
    'all_flags_off': True, 'hard_wall_seconds': 10800,
    'required_result': '317/317 ordered P50 prediction contents equal S1 shard0',
    'source_difference': 'Shipping retains S1 deadline fix2eba07d5 and empty-ASR fixea5cb92e; generic grounding rules match453ae9f1 exactly. Full source tree is not453ae9f1.',
    'source_policy': 'Provisional only; repeat if the controller freeze changes.'}
out = root / 'outputs/handoff/v22/C/v27C-Proof1-pre-plan.json'
with out.open('x') as f:
    json.dump(report, f, indent=2)
print(json.dumps(report))
