"""Rehearse both v26 proof transports; authorization deliberately forbids launch."""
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
work = root / 'rehearsal/proof-transport'
assert not work.exists()
work.mkdir()
prepared = root / 'rehearsal/controller-config/context'
current = load(prepared / 'release.json')
base = Path('kaggle/jobs/v23b-f5-c1646-wpm-all-public-01')
base_pre = load(base / 'cpu-preflight.json')
packed = base / 'input/p0-plan.zlib'
packed_pin = base_pre['shards'][0]['packed_sha256']
old_job = load('kaggle/jobs/v24b-s1-c21-013-paired-p0-01/cpu-preflight.json')
sources = {
    'proof1': Path('outputs/kaggle/v24b-s1-merge-01/collected/release/release.json'),
    'proof2': root / 'weights-export-context/release.json',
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

jobs = [('proof1', 'p50', 0), ('proof2', 'paired', 0),
        ('proof2', 'paired', 1), ('proof2', 'notebook', 0)]
reports = []
for proof, mode, shard in jobs:
    record = contexts[proof]
    release = record['release']
    job = f'v26b-preparation-{proof}-{mode}-p{shard}'
    plan = copy.deepcopy(old_job['plan'])
    plan.update(authorization='PREPARATION-ONLY-NOT-AUTHORIZED-TO-LAUNCH',
                policy='v26-B', mode=mode, job=job, shard=shard, seconds=50,
                source_commit=release['source_commit'],
                qualified_release_sha256=sha(record['directory'] / 'release.json'),
                reused_model_release_sha256=release['weights_export_sha256'],
                preparation_only=True, D_controller_freeze_required=True)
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
receipt = {'time': now().isoformat(), 'status': 'FOUR_PROVISIONAL_PROOF_TRANSPORTS_PASS',
    'source_commit': current['source_commit'], 'roundtrip_byte_identical': True,
    'sources': reports, 'new_GPU_job': False, 'new_upload': False,
    'dossier_in_notebook': False, 'dossier_source': str(root / 'f4-dossier-attachment'),
    'complete_dossier_notebook_result': 'Exceeds the packaging notebook 1000000-byte guard',
    'inference_config_pins_preserved': True, 'models_downloaded': False,
    'must_regenerate_after_D_freeze': True,
    'launch_guard': 'All four plans intentionally use an unsupported authorization marker. Do not push these notebooks. Regenerate from D actual freeze with live ownership/quota/admission and registered job caps.',
    'production_seal': False, 'GPU_proofs': False,
    'next': 'Final proof notebooks transport the exact frozen inference source/config only. Attach all1258 original dossier files plus4 receipt copies before seal; preserve inference pins and revalidate provenance.'}
atomic_json(work / 'receipt.json', receipt)
atomic_json('outputs/handoff/v22/v26B-proof-transport-preparation.json', receipt)
for name in ['B2C', 'B2D']:
    path = Path('outputs/handoff/v22') / (name + '.json')
    with locked(path):
        doc = load(path)
        doc['v261_proof_transport_preparation'] = receipt
        doc['updated_at'] = receipt['time']
        atomic_json(path, doc)
with (root / 'STATE.md').open('a') as handle:
    handle.write('\n' + receipt['time'] + ': Four provisional proof transports roundtrip byte-identically: Proof1 all-off/S1 P50p0; Proof2 F4/recovery pairedp0+pairedp1 and notebookp0. Each contains481 inference/config source pins. Full dossier exceeds the notebook size guard, so1262 training files stay for post-parity attachment. Preparatory authorization is deliberately rejected by the worker; regenerate after actual D freeze. No GPU or upload. Receipt rehearsal/proof-transport/receipt.json.\n')
print(json.dumps({'status': receipt['status'], 'bytes': [x['bytes'] for x in reports],
                  'source_files': [x['source_files'] for x in reports]}))
