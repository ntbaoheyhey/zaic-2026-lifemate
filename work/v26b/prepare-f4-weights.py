"""Prepare the fixed F4-final inference export; never authenticate or launch."""
import ast
import copy
import difflib
import json
import shutil
from pathlib import Path

from kaggle_common import BUS, atomic_json, load, now, sha
from v20_g1_evaluate import verify_files
from v22_release_entrypoint import configuration
from v24_release_prepare import notebook, overlay, restore

repo = Path.cwd()
main = repo.parents[1]
handoff = load(BUS / 'A2B.json')
selected = handoff['best_llm_now']
assert selected['checkpoint'] == 'F4-c6188'
assert selected['alpha'] == 1.0 and selected['public_score'] == 54.46
spec_path = main / selected['spec_path']
assert sha(spec_path) == selected['spec_sha256']
spec = load(spec_path)
assert 'soup' not in spec
assert spec['adapter_sha256'] == selected['adapter_sha256']
assert spec['base_sha256'] == selected['base_sha256']
assert spec['inference_transform'] == 'untied-merge-cache-i10'
assert sha(main / selected['public_file']) == selected['public_sha256']
reference = main / selected['frozen_inference_source']
source = Path('outputs/release/v24-solution1-c21-013/qualification-context')
s1 = load(source / 'release.json')
verify_files(source, s1['source_sha256'])


class PlainAdapterPath(ast.NodeTransformer):
    """Normalize only the reviewed inactive soup branches for this plain spec."""

    def visit_FunctionDef(self, node):
        return self.generic_visit(node) if node.name == 'attach_adapter' else node

    def visit_Assign(self, node):
        if len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id == 'soup_adapter':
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


helpers = [
    'scripts/v20_g1_evaluate.py', 'scripts/v208_merge_probe.py',
    'scripts/v20_model_download.py', 'scripts/v208_g1_eval_worker.py',
    'src/lifemate/backends.py', 'src/lifemate/cuda_cache.py',
]
comparisons = {}
for name in helpers:
    packaged, scored = source / 'package' / name, reference / name
    assert packaged.is_file() and scored.is_file(), name
    record = {'packaged_sha256': sha(packaged), 'scored_sha256': sha(scored),
              'byte_identical': packaged.read_bytes() == scored.read_bytes()}
    if not record['byte_identical']:
        assert name == 'scripts/v20_g1_evaluate.py'
        plain = PlainAdapterPath().visit(ast.parse(scored.read_text()))
        assert ast.dump(plain) == ast.dump(ast.parse(packaged.read_text()))
        record.update(plain_adapter_AST_equal=True, soup_selected=False,
                      difference='Scored source adds inactive soup-only branches.')
        record['diff'] = ''.join(difflib.unified_diff(
            scored.read_text().splitlines(True), packaged.read_text().splitlines(True),
            fromfile='scored-source', tofile='packaged-source'))
    comparisons[name] = record

work = Path('work/v26b/f4-weights-preparation')
assert not work.exists(), 'Preserve prepared source and notebook'
context = work / 'source'
context.mkdir(parents=True)
for name in s1['source_sha256']:
    target = context / name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source / name, target)
    if target.suffix == '.sh':
        target.chmod(0o755)
release = copy.deepcopy(s1)
release.pop('models', None)
release.update(status='source-only', checkpoint_spec_sha256=selected['spec_sha256'],
               reference_public_sha256=selected['public_sha256'],
               controller=configuration(spec['controller']),
               training_reproduction='weights-export-only-final-dossier-pending')
atomic_json(context / 'release.json', release)
prior = load('kaggle/jobs/v24b-s1-merge-01/cpu-preflight.json')
plan = copy.deepcopy(prior['plan'])
plan.update(job='v26b-f4-merge-01', policy='v26-B', spec=spec,
            source_commit=release['source_commit'])
assert plan['hard_wall_seconds'] == 3600 and plan['physical_gpu_hour_cap'] == 2
assert not plan['training']
assert plan['asr']['files_sha256'] == s1['models']['asr']['files_sha256']
base = Path('kaggle/jobs/v23b-f5-c1646-wpm-all-public-01')
pre = load(base / 'cpu-preflight.json')
packed = base / 'input/p0-plan.zlib'
payload = overlay(context, packed, pre['shards'][0]['packed_sha256'])
atomic_json(work / 'notebook.ipynb', notebook(payload, plan))
atomic_json(work / 'plan.local.json', plan)
restored = restore(payload, packed, work / 'roundtrip')
assert restored == release
verify_files(work / 'roundtrip', release['source_sha256'])
record = {
    'time': now().isoformat(), 'status': 'CPU_PREPARED_NOT_LAUNCHED', 'policy': 'v26-B',
    'purpose': 'Fixed F4-final inference weights for S2-pre; final controller comes from D freeze.',
    'job': plan['job'], 'checkpoint': 'F4-c6188', 'public_score': 54.46,
    'reference_sha256': selected['public_sha256'], 'source_commit': release['source_commit'],
    'source_is_final_controller': False, 'source_release_sha256': sha(context / 'release.json'),
    'spec_sha256': selected['spec_sha256'], 'merge_helper_comparison': comparisons,
    'source_files_verified': len(release['source_sha256']), 'transport_roundtrip': 'PASS',
    'notebook_bytes': (work / 'notebook.ipynb').stat().st_size,
    'notebook_sha256': sha(work / 'notebook.ipynb'), 'plan_sha256': sha(work / 'plan.local.json'),
    'wall_cap_hours': 1, 'physical_gpu_hour_cap': 2,
    'datasets': [load(base / 'input/dataset-metadata.json')['id'],
                 handoff['inference_contract']['asr']['dataset_slug']],
    'kernel_sources': [selected['source_kernel_slug']],
    'worker_authorization_note': 'Unchanged inherited v24 worker retains its schema marker; v26-B authorizes this preparation.',
    'before_launch': ['Finish S1 first', 'Register one V26B claim with this source evidence',
                      'Owned acc18/19/20; live inventory, dependency access, quota plus1h and claim lock',
                      'Confirm source/runtime full-suite and Ruff receipts before packaging'],
    'new_gpu_job': False, 'new_data_uploaded': False, 'weights_downloaded': False,
}
atomic_json(work / 'preflight.json', record)
atomic_json(BUS / 'v26B-F4-weights-preparation.json', record)
with Path('outputs/release/v26-s2-pre/STATE.md').open('a') as stream:
    stream.write('\n' + record['time'] + ': F4 weights-only notebook prepared at ' + str(work)
                 + '/notebook.ipynb. All474 source files roundtrip exactly. Five merge/runtime helpers equal the scored F4 source; the sixth has only inactive soup branches, with complete-module plain-path AST equality verified for this non-soup spec. No launch or download. This is not the final D controller source or B20 proof.\n')
print(json.dumps({key: record[key] for key in ['status', 'source_files_verified',
                 'transport_roundtrip', 'notebook_bytes', 'wall_cap_hours',
                 'new_gpu_job', 'weights_downloaded']}))
