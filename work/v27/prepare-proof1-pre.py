"""Prepare V27 V1 Proof-1-pre from the reviewed all-off controller and S1 weights."""
import copy
import json
import shutil
from pathlib import Path

from kaggle_common import atomic_json, load, locked, now, sha
from v20_g1_evaluate import verify_files
from v24_release_prepare import notebook, overlay, restore
from v26_release_config import CONFIG_PATH, FLAGS, configuration, runtime_selection
from v26_release_weights import bind_export

root = Path('outputs/release/v26-s2-pre')
work = root / 'proof1-pre-v27'
assert not work.exists()
work.mkdir()
prepared = root / 'rehearsal/controller-config-real-code/context'
current = load(prepared / 'release.json')
base = Path('kaggle/jobs/v23b-f5-c1646-wpm-all-public-01')
base_pre = load(base / 'cpu-preflight.json')
packed = base / 'input/p0-plan.zlib'
packed_pin = base_pre['shards'][0]['packed_sha256']
old_job = load('kaggle/jobs/v24b-s1-c21-013-paired-p0-01/cpu-preflight.json')
sources = {
    'proof1': Path('outputs/kaggle/v24b-s1-merge-01/collected/release/release.json'),
}
contexts = {}
for proof, exported_path in sources.items():
    context = work / proof
    context.mkdir()
    release = copy.deepcopy(current)
    for key in ['models', 'weights_export_sha256']:
        release.pop(key)
    release.update(status='source-only', training_reproduction='attach-complete-dossier-after-GPU-qualification')
    release['source_sha256'] = {n: pin for n, pin in current['source_sha256'].items()
                               if not n.startswith(('training_code/', 'qualification/'))}
    for name in release['source_sha256']:
        target = context / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(prepared / name, target)
    exported = load(exported_path)
    if proof == 'proof1':
        cfg = configuration(dict.fromkeys(FLAGS, False))
        atomic_json(context / CONFIG_PATH, cfg)
        release['source_sha256'][CONFIG_PATH] = sha(context / CONFIG_PATH)
        release['checkpoint_spec_sha256'] = exported['checkpoint_spec_sha256']
        release['reference_public_sha256'] = exported['reference_public_sha256']
        release['reference_status'] = 'provisional-all-off-S1-proof1'
    release = bind_export(release, exported, sha(exported_path))
    atomic_json(context / 'release.json', release)
    selected = runtime_selection(context, release, require_models=False)
    assert (selected['controller']['timeout'], selected['controller']['soft_deadline_seconds']) == (30, 27)
    assert selected['controller']['recover_empty_search'] is (proof == 'proof2')
    verify_files(context, release['source_sha256'])
    payload = overlay(context, packed, packed_pin)
    roundtrip = work / (proof + '-roundtrip')
    restored = restore(payload, packed, roundtrip)
    assert restored == release
    assert (roundtrip / 'release.json').read_bytes() == (context / 'release.json').read_bytes()
    verify_files(roundtrip, release['source_sha256'])
    contexts[proof] = {'directory': context, 'release': release, 'payload': payload}

jobs = [('proof1', 'p50', 0)]
reports = []
for proof, mode, shard in jobs:
    record = contexts[proof]
    release = record['release']
    job = 'v27b-proof1-pre-p50-p0-01'
    plan = copy.deepcopy(old_job['plan'])
    plan.update(authorization='USER-APPROVED v26-B', hard_wall_seconds=10800, physical_gpu_hour_cap=6,
                policy='v26-B', mode=mode, job=job, shard=shard, seconds=50,
                source_commit=release['source_commit'],
                qualified_release_sha256=sha(record['directory'] / 'release.json'),
                reused_model_release_sha256=release['weights_export_sha256'],
                preparation_only=False, D_controller_freeze_required=False, v27_authorization='codex-v27-single.md V1 Proof-1-pre', controller_commit='453ae9f1f3cafd4485cefbbfa2f75db458786f77')
    nb = notebook(record['payload'], plan)
    path = work / (job + '.ipynb')
    atomic_json(path, nb)
    atomic_json(work / (job + '.plan.json'), plan)
    assert path.stat().st_size < 1_000_000
    reports.append({'proof': proof, 'mode': mode, 'shard': shard,
                    'notebook': str(path), 'notebook_sha256': sha(path),
                    'bytes': path.stat().st_size,
                    'source_release_sha256': plan['qualified_release_sha256'],
                    'source_files': len(release['source_sha256']),
                    'models_pin': release['weights_export_sha256'],
                    'launch_authorization': plan['authorization']})
receipt = {'time': now().isoformat(), 'status': 'CPU_SEALED_PENDING_SEPARATE_CHECKER', 'source_commit': current['source_commit'], 'controller_commit': '453ae9f1f3cafd4485cefbbfa2f75db458786f77', 'roundtrip_byte_identical': True, 'sources': reports, 'datasets': old_job['datasets'], 'kernels': [load('outputs/release/v24-solution1-c21-013/merge-collection.json')['kernel_slug']], 'authorization': 'codex-v27-single.md V1 Proof-1-pre', 'reference': 'S1 exact P50 public half0,317 samples; all flags off; bit-identical content required', 'not_a_delivery_candidate': True, 'max_seconds': 10800}
atomic_json(work / 'receipt.json', receipt)
print(json.dumps({'status': receipt['status'], 'sources': reports}, indent=2))
