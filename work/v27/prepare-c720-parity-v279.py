"""Bind exact c720 remote export to unchanged VK2 qualification transports."""
import copy
import json
import shutil
from datetime import datetime
from zoneinfo import ZoneInfo

from c720_export_contract_v279 import BASE, BUS, ROOT, evidence, load, sha
from v20_g1_evaluate import verify_files
from v24_release_prepare import notebook, overlay, restore
from v26_release_config import runtime_selection
from v26_release_weights import bind_export

from lifemate.run_io import atomic_json

work = BASE / 'qualification-v279'
assert not work.exists()
exported, terminal, pins = evidence()
src = BASE / 'source-preparation-v279/source'
review = load(BUS / 'C/v27C-c720-source-v279.json')
assert review['verdict'] == 'GO' and review['source_release_sha256'] == sha(src / 'release.json')
current = load(src / 'release.json')
verify_files(src, current['source_sha256'])
assert current['source_commit'] == 'f616445c4b17ac671406813d2f2d62c985e3b3f4'
release = bind_export(current, exported, pins['release_sha256'])
source = work / 'source'
source.mkdir(parents=True)
for name in release['source_sha256']:
    path = source / name
    path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src / name, path)
atomic_json(source / 'release.json', release)
selected = runtime_selection(source, release, require_models=False)['controller']
assert selected['recover_empty_search'] and selected['date_table'] and selected['max_recovery_calls'] == 3
assert not selected['untranslated_fallback']
baseline = ROOT / '.worktrees/ship/kaggle/jobs/v23b-f5-c1646-wpm-all-public-01'
packed = baseline / 'input/p0-plan.zlib'
pre = load(baseline / 'cpu-preflight.json')
payload = overlay(source, packed, pre['shards'][0]['packed_sha256'])
assert restore(payload, packed, work / 'roundtrip') == release
verify_files(work / 'roundtrip', release['source_sha256'])
proof_root = ROOT / 'outputs/release/v26-s2-pre/proof1-pre-v27'
proof = load(proof_root / 'v27b-proof1-pre-p50-p0-01.plan.json')
assignments = [('p50', 0, 'acc4'), ('p50', 1, 'acc12'), ('p30', 0, 'acc6'), ('p30', 1, 'acc19'), ('notebook', 0, 'acc14')]
jobs = []
for mode, shard, account in assignments:
    assert account in load(BUS / 'LANES.json')['lanes']['A']['accounts']
    job = f'v27b-c720-{mode}-p{shard}-01'
    plan = copy.deepcopy(proof)
    plan.update(source_commit=release['source_commit'], job=job, mode=mode, shard=shard,
        seconds=30 if mode == 'p30' else 50, hard_wall_seconds=10800, physical_gpu_hour_cap=6,
        qualified_release_sha256=sha(source / 'release.json'), reused_model_release_sha256=pins['release_sha256'],
        D_controller_freeze_required=True, v27_authorization='codex-v27-single.md v27.9 sectionT rolling c720 leader')
    atomic_json(work / (job + '.plan.json'), plan)
    atomic_json(work / (job + '.ipynb'), notebook(payload, plan))
    jobs.append({'job': job, 'mode': mode, 'shard': shard, 'account': account, 'wall_cap_hours': 3,
        'plan_sha256': sha(work / (job + '.plan.json')), 'notebook_sha256': sha(work / (job + '.ipynb'))})
receipt = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'status': 'PREPARED_REQUIRE_CHECKER_ACCESS_ADMISSION',
    'source_commit': release['source_commit'], 'controller_commit': release['controller_commit'],
    'source_release_sha256': sha(source / 'release.json'), 'jobs': jobs,
    'datasets': load(proof_root / 'receipt.json')['datasets'], 'kernels': [terminal['kernel_slug']],
    'export_evidence': pins, 'reference_public_sha256': release['reference_public_sha256'], 'public_score': 58.33,
    'GPU_started': False, 'local_models_required_before_image_build': True,
    'remote_tensor_rehash_required_before_inference': True, 'finish_by': '2026-11-16T12:30:00+07:00'}
atomic_json(work / 'receipt.json', receipt)
print(json.dumps({'status': receipt['status'], 'jobs': jobs}))
