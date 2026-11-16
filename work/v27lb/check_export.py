"""Independently reconstruct export transport and bind it to raw public inputs."""
import ast
import base64
import hashlib
import json
import sys
import zlib
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).parent
sys.path[:0] = [str(ROOT / p) for p in ('scripts', '.worktrees/ship/scripts', 'src')]
from v20_g1_evaluate import verify_files
from v24_release_prepare import restore
from v26a_public_results import public_evidence
from v27a_soup import checked_soup

load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()

job = sys.argv[1]
revision = int(sys.argv[2]) if len(sys.argv) > 2 else 1
assert revision >= 1
assert job.startswith('v27lb-')
work = HERE / 'exports' / job
plan, pre, manifest = [load(work / n) for n in ('plan.local.json', 'preflight.json', 'source/release.json')]
public, _, spec, collected = public_evidence(ROOT, pre['public_job'], g1=True)
assert plan['spec'] == spec and plan['model'] == public['model']
assert plan['session'] == 'V27LB' and plan['job'] == job
assert plan['training'] is False and plan['mode'] == 'merge'
assert plan['hard_wall_seconds'] == 3600 and plan['physical_gpu_hour_cap'] == 2
assert plan['asr']['files_sha256'] == spec['asr_sha256']
assert manifest['status'] == 'source-only' and 'models' not in manifest
assert manifest['checkpoint_spec_sha256'] == public['pins']['spec.json']
binding = load(ROOT / pre['binding_receipt'])
assert binding['verdict'] == 'GO' and binding['spec'] == spec
assert binding['sha256'] == sha(ROOT / binding['file']) == pre['public_sha256']
assert manifest['reference_public_sha256'] == binding['sha256']
assert binding['collection_sha256'] == sha(collected / 'collection.json')
assert pre['collection_sha256'] == sha(collected / 'collection.json')
assert sha(ROOT / pre['binding_receipt']) == pre['binding_sha256']
source_names = ['scripts/v20_g1_evaluate.py', 'scripts/v208_merge_probe.py',
                'scripts/v20_model_download.py', 'scripts/v208_g1_eval_worker.py',
                'src/lifemate/backends.py', 'src/lifemate/cuda_cache.py']
if 'soup' in spec:
    checked_soup(ROOT, public)
    source_names += ['scripts/v23_soup.py', 'scripts/wiseft_audio.py']
baseline_root = ROOT / 'outputs/release/v27-s3/weights-preparation-r02/source'
baseline = load(baseline_root / 'release.json')
expected_pins = dict(baseline['source_sha256'])
for name in source_names:
    raw = base64.b64decode(public['files'][name], validate=True)
    assert hashlib.sha256(raw).hexdigest() == public['pins'][name]
    expected_pins['package/' + name] = public['pins'][name]
if 'soup' in spec:
    expected_pins['package/scripts/v27lb_export_worker.py'] = sha(HERE / 'export_remote.py')
assert manifest['source_sha256'] == expected_pins
verify_files(work / 'source', expected_pins)
assert sha(work / 'source/package/scripts/v24_release_worker.py') == sha(baseline_root / 'package/scripts/v24_release_worker.py')
assert sha(work / 'source/package/scripts/v22_release_qualify.py') == sha(baseline_root / 'package/scripts/v22_release_qualify.py')
nb = load(work / 'notebook.ipynb')
assert len(nb['cells']) == 1
code = ''.join(nb['cells'][0]['source'])
compile(code, '<independent-export-check>', 'exec')
tree = ast.parse(code)
assignments = {n.targets[0].id: n.value for n in tree.body
               if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)}
assert ast.literal_eval(assignments['plan']) == plan
packed_payload = ast.literal_eval(assignments['payload'].args[0].args[0].args[0])
payload = json.loads(zlib.decompress(base64.b64decode(packed_payload)))
assert payload['release'].encode() == (work / 'source/release.json').read_bytes()
expected_worker = 'v27lb_export_worker.py' if 'soup' in spec else 'v24_release_worker.py'
assert f"root/'package/scripts/{expected_worker}'" in code
assert "CUDA_VISIBLE_DEVICES='0'" in code
packed = ROOT / '.worktrees/ship/kaggle/jobs/v23b-f5-c1646-wpm-all-public-01/input/p0-plan.zlib'
assert sha(packed) == payload['baseline_plan_sha256']
assert restore(payload, packed, work / 'checker-roundtrip') == manifest
verify_files(work / 'checker-roundtrip', expected_pins)
claims = load(ROOT / 'outputs/handoff/kaggle-claims.json')['claims']
specs = [spec] + ([spec['soup']['second']] if 'soup' in spec else [])
expected_kernels = []
for item in specs:
    claim = next(c for c in claims if c['job'] == item['job'])
    assert claim['status'] == 'done' and claim['notebook_version'] == 1
    expected_kernels.append(claim['kernel_slug'])
assert pre['kernels'] == expected_kernels
suffix = '' if revision == 1 else f'-r{revision:02d}'
target = ROOT / 'outputs/handoff/v22/C' / ('v27C-' + job + '-plan' + suffix + '.json')
assert not target.exists()
report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'verdict': 'GO',
          'scope': 'Speculative inference export transport only; no selection, result, parity, or image approval.',
          'job': job, 'public_job': pre['public_job'], 'public_sha256': pre['public_sha256'],
          'plan_sha256': sha(work / 'plan.local.json'), 'notebook_sha256': sha(work / 'notebook.ipynb'),
          'source_release_sha256': sha(work / 'source/release.json'), 'preflight_sha256': sha(work / 'preflight.json'),
          'collection_sha256': sha(collected / 'collection.json'), 'source_files_rehashed': len(expected_pins),
          'unchanged_base_merge_and_bake': True, 'soup_second_bound': 'soup' in spec,
          'source_roundtrip': 'PASS', 'producer_metrics_read': False,
          'learn_entry': 'research/lifemate/v27-LEARN-B.md', 'training': False}
target.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({k: report[k] for k in ('job', 'verdict', 'source_files_rehashed', 'soup_second_bound')}))
