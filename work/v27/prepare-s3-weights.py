"""Prepare G1d c360 inference export using the already proven S1b merge worker."""
import ast
import base64
import copy
import hashlib
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / '.worktrees/ship/scripts'), str(root / 'src')]
from v20_g1_evaluate import verify_files
from v24_release_prepare import notebook, overlay, restore
from lifemate.run_io import atomic_json

def load(path):
    return json.loads(path.read_text())
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

selected = load(root / 'outputs/handoff/v22/A2B.json')['best_llm_now']
assert selected['checkpoint'] == 'G1d-c360' and selected['public_score'] == 57.65 and selected['alpha'] == 1
checked = load(root / 'outputs/handoff/v22/C/v27C-public-score-bindings.json')
assert checked['verdict'] == 'GO' and checked['rows'][0]['sha256'] == selected['public_sha256']
spec_path = root / selected['spec_path']
assert sha(spec_path) == selected['spec_sha256']
spec = load(spec_path)
assert 'soup' not in spec and spec['adapter_sha256'] == selected['adapter_sha256']
assert sha(root / selected['public_file']) == selected['public_sha256']
public = load(root / selected['public_plan'])
source = root / 'outputs/release/v27-s1b/context'
baseline = load(source / 'release.json')
assert baseline['status'] == 'sealed'
verify_files(source, baseline['source_sha256'])

class PlainAdapterPath(ast.NodeTransformer):
    def visit_FunctionDef(self, node):
        return self.generic_visit(node) if node.name == 'attach_adapter' else node
    def visit_Assign(self, node):
        if len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and node.targets[0].id == 'soup_adapter':
            assert isinstance(node.value, ast.Constant) and node.value.value is None
            return None
        return node
    def visit_If(self, node):
        condition = ast.unparse(node.test)
        if condition in ("'soup' in spec", 'soup_adapter is not None'):
            assert not node.orelse
            return None
        if condition == 'soup_adapter is None':
            return [self.visit(item) for item in node.body]
        return self.generic_visit(node)

comparisons = {}
helpers = ['scripts/v20_g1_evaluate.py', 'scripts/v208_merge_probe.py', 'scripts/v20_model_download.py',
           'scripts/v208_g1_eval_worker.py', 'src/lifemate/backends.py', 'src/lifemate/cuda_cache.py']
for name in helpers:
    measured = base64.b64decode(public['files'][name], validate=True)
    assert hashlib.sha256(measured).hexdigest() == public['pins'][name]
    packaged = source / 'package' / name
    same = measured == packaged.read_bytes()
    if not same:
        assert name == 'scripts/v20_g1_evaluate.py'
        assert ast.dump(PlainAdapterPath().visit(ast.parse(measured))) == ast.dump(ast.parse(packaged.read_bytes()))
    comparisons[name] = {'scored_sha256': public['pins'][name], 'packaged_sha256': sha(packaged),
                         'byte_identical': same, 'plain_adapter_AST_equal': True}
work = root / 'outputs/release/v27-s3/weights-preparation-r02'
assert not work.exists()
context = work / 'source'
context.mkdir(parents=True)
release = copy.deepcopy(baseline)
release.pop('models', None)
release.pop('qualification', None)
release['source_sha256'] = {n: pin for n, pin in baseline['source_sha256'].items() if not n.startswith(('training_code/', 'qualification/'))}
for name in release['source_sha256']:
    target = context / name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source / name, target)
release.update(status='source-only', checkpoint_spec_sha256=selected['spec_sha256'],
               reference_public_sha256=selected['public_sha256'],
               training_reproduction='G1d-weight-export-only-complete-reproduction-dossier-required-before-seal')
atomic_json(context / 'release.json', release)
prior = load(root / '.worktrees/ship/kaggle/jobs/v24b-s1-merge-01/cpu-preflight.json')
plan = copy.deepcopy(prior['plan'])
job = 'v27b-g1d-first-merge-01'
plan.update(job=job, policy='v27', spec=spec, source_commit=release['source_commit'],
            v27_authorization='codex-v27-single.md v27.5 V7 S3 G1d-first')
assert plan['hard_wall_seconds'] == 3600 and plan['physical_gpu_hour_cap'] == 2 and not plan['training']
assert plan['asr']['files_sha256'] == baseline['models']['asr']['files_sha256']
base = root / '.worktrees/ship/kaggle/jobs/v23b-f5-c1646-wpm-all-public-01'
base_pre = load(base / 'cpu-preflight.json')
packed = base / 'input/p0-plan.zlib'
payload = overlay(context, packed, base_pre['shards'][0]['packed_sha256'])
atomic_json(work / 'notebook.ipynb', notebook(payload, plan))
atomic_json(work / 'plan.local.json', plan)
restored = restore(payload, packed, work / 'roundtrip')
assert restored == release and (work / 'roundtrip/release.json').read_bytes() == (context / 'release.json').read_bytes()
verify_files(work / 'roundtrip', release['source_sha256'])
bus = load(root / 'outputs/handoff/v22/A2B.json')
receipt = {'time': datetime.now().astimezone().isoformat(), 'status': 'CPU_PREPARED_AWAIT_SEPARATE_CHECKER',
    'job': job, 'checkpoint': selected['checkpoint'], 'public_score': 57.65,
    'public_sha256': selected['public_sha256'], 'spec_sha256': selected['spec_sha256'],
    'source_release_sha256': sha(context / 'release.json'), 'plan_sha256': sha(work / 'plan.local.json'),
    'notebook_sha256': sha(work / 'notebook.ipynb'), 'notebook_bytes': (work / 'notebook.ipynb').stat().st_size,
    'source_files_verified': len(release['source_sha256']), 'merge_helper_comparison': comparisons,
    'datasets': [load(base / 'input/dataset-metadata.json')['id'], bus['inference_contract']['asr']['dataset_slug']],
    'kernels': [selected['source_kernel_slug']], 'wall_cap_hours': 1, 'physical_gpu_hour_cap': 2,
    'account_preferred': 'acc4', 'transport_roundtrip': 'PASS', 'source_is_final_controller': False,
    'training': False, 'new_data_upload': False, 'GPU_started': False,
    'note': 'Weights-only inference export. Full G1d/controller source, dossier, parity, K1-K4 and C4 remain required for S3.'}
atomic_json(work / 'preflight.json', receipt)
print(json.dumps({k: receipt[k] for k in ('job', 'status', 'notebook_bytes', 'source_files_verified')}))
