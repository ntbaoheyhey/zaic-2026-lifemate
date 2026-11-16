"""Reconstruct the retained T4 package; this is not an A30 validation."""
import hashlib
import json
import math
import shutil
import subprocess
from pathlib import Path

from artifact_copy import copy_artifact
from autopilot_state import atomic_write, now
from count_model_tensors import read_headers
from cuda_latency import digest
from kaggle_public_gate import frozen_backend_plan
from prepare_cuda_release import runtime_constraints
from retrieval_public_gate import load_retrieval_reference, select_retrieval_snapshot
from submission_entrypoint import verify_package

job = Path('outputs/kaggle/v11-p-retrieval-a152-01')
out = Path('outputs/release/pipeline-03')
assert not out.exists()
assert not Path('outputs/handoff/mac-model.lockdir').exists(), 'Wait for R Mac slot'
assert not Path('outputs/handoff/disk-cleanup.lockdir').exists()
assert not json.loads(Path('outputs/autopilot-state.json').read_text())['user_paused']
assert shutil.disk_usage('.').free / 2**30 >= 200
assert not list(Path('outputs/release/pipeline-01/package/models').rglob('*.safetensors')), 'Retire old duplicate release first'
record = json.loads((job / 'run.json').read_text())
run, report = load_retrieval_reference(job, job / 'score-01.json', 'main-mmr-quota')
best = json.loads(Path('research/lifemate/BEST.json').read_text())
assert best == json.loads(Path('outputs/BEST.json').read_text())
select_retrieval_snapshot(record, best, report)
backend = frozen_backend_plan(job / 'kernel/notebook.ipynb', record, run, report, job / 'payload/package')
assert backend['retrieval_arm'] == 'main-mmr-quota'
measured = job / 'results/package.json'
meta = json.loads(measured.read_text())
assert digest(measured) == report['package_sha256'] == run['config']['package_sha256']
assert meta['files_sha256'] == run['source_sha256']
assert not meta['requires_model_download'] and meta['config']['timeout'] == 30
roles = {'llm': Path('models/v10-d-main-download/merged-llm-fp16'), 'asr': Path('models/v7-b-asr2-fp16-01')}
resolved, generated = {}, {}
for relative, expected in meta['files_sha256'].items():
    parts = Path(relative).parts
    assert not Path(relative).is_absolute() and '..' not in parts
    candidates = [job / 'payload/package' / relative, Path('outputs/release/pipeline-02/package') / relative]
    if len(parts) == 3 and parts[0] == 'models':
        candidates.insert(0, roles[parts[1]] / parts[2])
    source = next((p for p in candidates if p.is_file() and digest(p) == expected), None)
    if source is not None:
        resolved[relative] = source
        continue
    assert len(parts) == 3 and parts[0] == 'models' and parts[2] == 'download-manifest.json', relative
    raw = (json.dumps(run['models'][parts[1]]['manifest'], ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode()
    assert hashlib.sha256(raw).hexdigest() == expected
    generated[relative] = raw
runtime = run['config']['device']
assert runtime['dtype'] == 'float16' and runtime['gpu_name'] == 'Tesla T4'
constraints = runtime_constraints((job / 'results/paired-retrieval-requirements.txt').read_text(), runtime)
prior = json.loads(Path('outputs/release/pipeline-02/release.json').read_text())
image = json.loads(subprocess.check_output(['docker', 'image', 'inspect', prior['runtime_image']], text=True))[0]
assert image['Id'] == prior['runtime_image_id']
out.mkdir(parents=True)
for relative, source in resolved.items():
    target = out / 'package' / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    copy_artifact(source, target)
for relative, raw in generated.items():
    target = out / 'package' / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(raw)
shutil.copy2(measured, out / 'package/package.json')
verify_package(out / 'package')
shutil.copy2('scripts/cuda_release_entrypoint.py', out / 'cuda_release_entrypoint.py')
runtime = {**runtime, 'packages': {**runtime['packages'], 'huggingface-hub': '1.10.1', 'flash-linear-attention': '0.6.0', 'fla-core': '0.6.0'}}
release = {
    'id': 'pipeline-03', 'name': 'pipeline-03 main MMR ASR2',
    'best_id': best['id'], 'measured_best_id': meta['best_id'],
    'source_commit': record['source_commit'],
    'best_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
    'source_snapshot': str(measured), 'gate_id': record['id'],
    'package_sha256': digest(measured), 'entrypoint_sha256': digest(out / 'cuda_release_entrypoint.py'),
    'backend': backend, 'runtime': runtime,
    'runtime_image': prior['runtime_image'], 'runtime_image_id': prior['runtime_image_id'],
    'architecture': 'linux/amd64', 'watchdog_seconds': 30,
    'quality_retained': True, 'quality_score': best['scores_kaggle']['score'],
    'quality_delta_vs_pipeline02': best['retention']['delta_points'],
    'quality_ci95': best['retention']['ci95'], 'timeouts_dev_a': best['scores_kaggle']['timeouts'],
    'gate_passed': False, 'gpu_docker_gate_passed': False, 'final_candidate': False,
    'gpu_smoke_passed': False, 'structural_smoke_passed': False,
    'status': 'prepared-not-validated',
    'dtype_note': 'Exact measured auto policy retained: FP16 on T4; A30 may select BF16. No A30 claim or fixed-FP16 gate bypass.',
    'created_at': now(),
}
atomic_write(out / 'release.json', release)
docker = Path('outputs/release/pipeline-02/Dockerfile').read_text().replace('pipeline-02 main E5 ASR2', release['name'])
(out / 'Dockerfile').write_text(docker)
(out / '.dockerignore').write_text('**/__pycache__\n**/*.pyc\n*.tar*\nverification/\n*.log\n')
(out / 'runtime-requirements.txt').write_text(constraints)
audit = {}
for role in roles:
    headers, files = read_headers(out / 'package/models' / role)
    audit[role] = {'elements': sum(math.prod(s['shape']) for s in headers.values()), 'files': files, 'weight_sha256': digest(out / 'package/models' / role / 'model.safetensors')}
audit['total'] = audit['llm']['elements'] + audit['asr']['elements']
assert audit['llm']['elements'] < 5e9 and audit['total'] < 6e9
atomic_write(out / 'tensor-audit.json', audit)
atomic_write(out / 'preparation.json', {
    'time': now(), 'sealed_package_sha256': digest(measured), 'all_measured_file_hashes_match': True,
    'files': len(meta['files_sha256']), 'tensor_budget_pass': True,
    'models_copied_with_apfs_clone': True, 'no_model_inference_on_mac': True,
    'retention_reference': str(job / 'terminal-review-01.json'), 'A30_validated': False,
})
print(json.dumps({'out': str(out), 'files': len(meta['files_sha256']), 'package_sha256': digest(measured), 'tensor_total': audit['total']}), flush=True)
