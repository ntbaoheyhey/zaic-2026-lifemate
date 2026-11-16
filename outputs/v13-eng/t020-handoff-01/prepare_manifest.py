import hashlib
import json
from pathlib import Path

ROOT = Path('outputs/v13-eng/t020-handoff-01/metadata')
OUT = Path('docs/team/baseline-runtime.json')
PLAN = json.loads(Path('outputs/v13-eng/t020-handoff-01/plan.json').read_text())
EXTRA = json.loads(Path('outputs/v13-eng/t020-handoff-01/access-and-docs-plan.json').read_text())
PINS = PLAN['source_sha256'] | EXTRA['input_sha256']
for path, digest in PINS.items():
    if hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != digest:
        raise ValueError('Frozen metadata changed')
def read(path):
    return json.loads((ROOT / path).read_text())
best = read('research/lifemate/BEST.json')
release = read('outputs/release/pipeline-03/release.json')
package = read('outputs/release/pipeline-03/package/package.json')
audit = read('outputs/release/pipeline-03/tensor-audit.json')
verify = read('outputs/release/pipeline-03/verification.json')
runtime_run = read('outputs/kaggle/v11-p-retrieval-a152-01/results/paired-retrieval/audio152-main-mmr-quota.run.json')
phase0 = read('outputs/v13-eng/phase0-01/package-integrity.json')
cpu = read('outputs/v13-eng/t018-setup-01/report.json')
assert release['best_id'] == best['id']
assert release['package_sha256'] == runtime_run['config']['package_sha256']
assert release['package_sha256'] == hashlib.sha256((ROOT / 'outputs/release/pipeline-03/package/package.json').read_bytes()).hexdigest()
for key, value in runtime_run['config']['device'].items():
    if key == 'packages':
        assert all(release['runtime'][key][k] == v for k, v in value.items())
    else:
        assert release['runtime'][key] == value
assert package['config'] == runtime_run['config']['controller']
assert all(x['pass'] and x['actual'] == package['files_sha256'][x['file']] for x in phase0['checks'])
assert len(phase0['checks']) == len(package['files_sha256']) == 68
models = {}
for role, merged_key, best_key in [('llm','model','llm'),('asr','asr','asr')]:
    merged = package['merged_checkpoints'][merged_key]
    assert audit[role]['weight_sha256'] == merged['files_sha256']['model.safetensors']
    assert audit[role]['weight_sha256'] == package['files_sha256'][f'models/{role}/model.safetensors']
    assert audit[role]['elements'] == merged['parameters']
    info = best[best_key]
    models[role] = {
        'base_model': info['base_model'], 'base_revision': info['base_revision'],
        'selected_checkpoint': info['selected_checkpoint'], 'license': merged['license'],
        'parameters': audit[role]['elements'], 'weight_sha256': audit[role]['weight_sha256'],
        'files_sha256': merged['files_sha256'],
        'export_run_sha256': merged['export_run_sha256'],
    }
assert sum(m['parameters'] for m in models.values()) == audit['total'] == 5321691648
for key in ['manifest_sha256','examples_sha256','original_manifest_sha256']:
    assert best['retrieval']['pin'][key] == package['fewshot']['runtime_pin'][key]
access = {}
for part in ['part0','part1']:
    p = f'notebooks/pipeline-03/{part}/kernel-metadata.json'
    meta = read(p)
    assert meta['is_private'] is True
    access[part] = {
        k: meta[k] for k in ['id','dataset_sources','kernel_sources','is_private','enable_internet']
    }
    access[part]['tracked_notebook_sha256'] = PINS[f'notebooks/pipeline-03/{part}/notebook.ipynb']
manifest = {
    'schema': 1, 'ticket': 'T-020', 'created_at': PLAN['created_at'],
    'status': 'RETAINED BASELINE; v13 NOT LOCKED; final_candidate=false',
    'best_id': best['id'],
    'measured_source_commit': release['source_commit'],
    'gate_run_fingerprint': release['backend']['gate_run_fingerprint'],
    'models': models, 'total_parameters': audit['total'],
    'inference': package['config'], 'retrieval': best['retrieval']['pin'],
    'asr': {k: best['asr'][k] for k in ['model_key','context','postprocess','language','max_tokens','selected_checkpoint']},
    'measured_runtime': release['runtime'],
    'runtime_policy': {
        'cuda_dtype_override': release['backend']['cuda_dtype'],
        'meaning': 'Historical auto dtype, observed FP16 on T4. A30 can select BF16; no A30 validation.',
        'runtime_requirements_sha256': PINS['outputs/release/pipeline-03/runtime-requirements.txt'],
        'runtime_requirements_lines': len((ROOT/'outputs/release/pipeline-03/runtime-requirements.txt').read_text().splitlines()),
        'requirements_scope': 'Observed whole Kaggle environment, not a portable installer or minimal dependency lock.',
        'fresh_gpu_install_verified': False, 'inference_network_isolation_verified_by_T020': False,
    },
    'sealed_package': {
        'manifest_sha256': release['package_sha256'],
        'files_sha256': package['files_sha256'],
        'verification': '68 files rehashed in Phase0; T020 reuses those receipts and checks their consistency, without rehashing model bodies.',
        'release_wrapper_sha256': release['entrypoint_sha256'],
        'measured_source_snapshot': release['source_snapshot'],
    },
    'historical_metadata_caveats': {
        'package_best_id': package['best_id'],
        'package_training_status': package['training_status'],
        'release_measured_best_id': release['measured_best_id'],
        'interpretation': 'These inherited labels were retained in frozen artifacts. Identity follows the nested merged_checkpoints, 68 file hashes, paired MMR runtime arm and current BEST. Never infer base/E5 execution from an old top-level label.',
    },
    'docker': {
        'runtime_image': release['runtime_image'], 'runtime_image_id': release['runtime_image_id'],
        'image_id': verify['image']['Id'], 'architecture': release['architecture'],
        'structural_smoke': verify['structural_smoke'],
        'gpu_container_inference_tested': verify['gpu_container_inference_tested'],
        'A30_measured': verify['A30_measured'],
        'distribution': 'Local image IDs are not pullable registry digests. No portable pipeline03 Docker archive is verified by this ticket.',
    },
    'private_access': access,
    'quality': {
        'panel': 'dev-A audio 152', 'hardware': 'Kaggle T4 x2 / FP16 / pip',
        'score': best['scores_kaggle']['score'], 'timeouts': best['scores_kaggle']['timeouts'],
        'p95_seconds': best['scores_kaggle']['p95_seconds'],
        'result_sha256': best['scores_kaggle']['artifacts_sha256'],
        'retention_delta': best['retention']['delta_points'], 'retention_ci95': best['retention']['ci95'],
        'selection_policy': 'Historical v11 retention; not a passed v13 big-bet gate.',
    },
    'accepted_cpu_setup': {
        'ticket': 'T-018','source_commit':cpu['source_commit'],'environments':cpu['environments'],
        'main_tests':cpu['main']['tests'],'main_skips':cpu['main']['skipped'],
        'limitations':cpu['limitations'],
    },
    'receipt_resolution': {'snapshot_root': 'outputs/v13-eng/t020-handoff-01/metadata', 'meaning': 'source_receipt_sha256 pins preparation inputs at plan time, including old entrypoint text; it does not assert that the current live source paths still have those bytes. Prefix each relative source path with snapshot_root to resolve the immutable local receipt. Private receipt bodies are not included in Git.'},
    'source_receipt_sha256': PINS,
}
if OUT.exists():
    raise ValueError('Preserve previous manifest')
OUT.write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+'\n')
print(json.dumps({'path':str(OUT),'bytes':OUT.stat().st_size,'files':len(package['files_sha256']),'parameters':audit['total']}))
