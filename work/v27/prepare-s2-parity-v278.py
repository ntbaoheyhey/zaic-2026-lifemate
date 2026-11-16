"""Prepare fallback F4 qualification on the same VK2 source during S3 build."""
import copy
import hashlib
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / '.worktrees/ship/scripts'), str(root / '.worktrees/ship/src')]
from v20_g1_evaluate import verify_files
from v24_release_prepare import notebook, overlay, restore
from v26_release_weights import MATCHED, bind_export
from v26_release_config import runtime_selection
from lifemate.run_io import atomic_json
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
source3 = root / 'outputs/release/v27-s3/qualification-preparation-v278/source'
prior = load(source3 / 'release.json')
verify_files(source3, prior['source_sha256'])
work = root / 'outputs/release/v26-s2-pre/qualification-preparation-v278'
assert not work.exists()
source = work / 'source'
source.mkdir(parents=True)
export_path = root / 'outputs/release/v26-s2-pre/weights-export-context/release.json'
exported = load(export_path)
assert sha(export_path) == 'acc50b85529feff6f6eb59546c400f058b15b44555e73ee949cf2d4917fd97c0'
record = load(root / 'outputs/public/v26d-f4-public-recovery-03-public.score.json')
assert record['public_score'] == 55.62 and record['checkpoint'] == 'F4-c6188'
assert sha(root / record['file']) == record['sha256']
review = load(root / record['C_review'])
assert sha(root / record['C_review']) == record['C_review_sha256']
for name in prior['source_sha256']:
    target = source / name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source3 / name, target)
release = copy.deepcopy(prior)
release.pop('models')
release.pop('weights_export_sha256')
release.update(status='source-only', reference_public_sha256=record['sha256'],
    reference_status='CN4-F4-c6188-recovery-only-scored55.62',
    training_reproduction='checked-F4-dossier-required-before-seal')
for field in MATCHED:
    release[field] = copy.deepcopy(exported[field])
config = load(root / 'work/v27/freeze/F4-final.json')
atomic_json(source / 'config/controller.json', config)
release['source_sha256']['config/controller.json'] = sha(source / 'config/controller.json')
release = bind_export(release, exported, sha(export_path))
atomic_json(source / 'release.json', release)
selected = runtime_selection(source, release, require_models=False)['controller']
assert selected['recover_empty_search'] and not selected['date_table'] and not selected['untranslated_fallback']
assert selected['max_recovery_calls'] == 3
baseline = root / '.worktrees/ship/kaggle/jobs/v23b-f5-c1646-wpm-all-public-01'
packed = baseline / 'input/p0-plan.zlib'
payload = overlay(source, packed, load(baseline / 'cpu-preflight.json')['shards'][0]['packed_sha256'])
assert restore(payload, packed, work / 'roundtrip') == release
verify_files(work / 'roundtrip', release['source_sha256'])
proof = load(root / 'outputs/release/v26-s2-pre/proof1-pre-v27/v27b-proof1-pre-p50-p0-01.plan.json')
jobs = []
for mode, shard, account, cap in [('p50', 0, 'acc3', 10800), ('p50', 1, 'acc19', 10800),
                                 ('p30', 0, 'acc11', 10800), ('p30', 1, 'acc12', 10800),
                                 ('notebook', 0, 'acc14', 5400)]:
    job = f'v27b-s2pre-{mode}-p{shard}-01'
    plan = copy.deepcopy(proof)
    plan.update(source_commit=release['source_commit'], job=job, mode=mode, shard=shard,
        seconds=30 if mode == 'p30' else 50, hard_wall_seconds=cap, physical_gpu_hour_cap=cap / 1800,
        qualified_release_sha256=sha(source / 'release.json'), reused_model_release_sha256=sha(export_path),
        D_controller_freeze_required=True, v27_authorization='codex-v27-single.md v27.8 VK2/V7 fallback qualification')
    atomic_json(work / (job + '.plan.json'), plan)
    atomic_json(work / (job + '.ipynb'), notebook(payload, plan))
    jobs.append({'job': job, 'mode': mode, 'shard': shard, 'account': account,
        'wall_cap_hours': cap / 3600, 'plan_sha256': sha(work / (job + '.plan.json')),
        'notebook_sha256': sha(work / (job + '.ipynb'))})
claims = load(root / 'outputs/handoff/kaggle-claims.json')['claims']
export_claim = next(c for c in claims if c['job'] == 'v26b-f4-merge-01')
assert export_claim['status'] == 'done' and export_claim['notebook_version'] == 1
old = load(root / 'outputs/release/v27-s3/qualification-preparation-v278/receipt.json')
atomic_json(work / 'receipt.json', {'time': datetime.now().astimezone().isoformat(),
    'status': 'CPU_PREPARED_REQUIRE_CHECK_AND_FRESH_ADMISSION',
    'source_commit': release['source_commit'], 'controller_commit': release['controller_commit'],
    'source_release_sha256': sha(source / 'release.json'), 'source_files': len(release['source_sha256']),
    'jobs': jobs, 'datasets': old['datasets'], 'kernels': [export_claim['kernel_slug']],
    'reference_public_sha256': record['sha256'], 'public_score': 55.62,
    'new_training': False, 'new_data_upload': False, 'GPU_started': False,
    'scope': 'Fallback qualification uses otherwise idle accounts; the local Docker build order remains S3 before S2-pre.'})
print(json.dumps({'status': 'PREPARED', 'jobs': jobs, 'source_commit': release['source_commit']}))
