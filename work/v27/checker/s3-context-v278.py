"""Re-derive S3 context identity before the staging build."""
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(root / '.worktrees/ship/scripts'), str(root / '.worktrees/ship/src'),
               '/Users/bao/.codex/worktrees/c-asr/zaic/work/c-analysis']
from v20_g1_evaluate import verify_files
from v22_release_reproduction import verify
from v24_release_collect import verify_model
from v26_f4_validate import support_references
from lifemate.run_io import atomic_json
load = lambda p: json.loads(Path(p).read_text())
def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
out = root / 'outputs/release/v27-s3'
context = out / 'context-v278'
source = out / 'qualification-preparation-v278/source'
release, qualified = load(context / 'release.json'), load(source / 'release.json')
assert release['status'] == qualified['status'] == 'qualification'
ignored = {'source_sha256', 'training_reproduction'}
assert {k: v for k, v in release.items() if k not in ignored} == {k: v for k, v in qualified.items() if k not in ignored}
inference = lambda r: {k: v for k, v in r['source_sha256'].items() if not k.startswith('training_code/')}
assert inference(release) == inference(qualified)
verify_files(context, release['source_sha256'])
descriptor = verify(context, release)
assert descriptor['complete_attachable']
for ref in support_references(context / 'training_code'):
    assert (context / 'training_code' / ref).is_file()
for model, record in release['models'].items():
    verify_model(context / 'package/models' / model, record)
review = load(root / 'outputs/handoff/v22/C/v27C-VK2-source.json')
assert review['verdict'] == 'GO'
for name, pin in review['source_sha256'].items():
    if not name.startswith('tests/'):
        assert sha(context / 'package' / name) == pin
assert 'ensure_submission.py' in (context / 'predict.sh').read_text()
recipe = (context / 'Dockerfile').read_text()
assert 'WORKDIR /code' in recipe and 'ln -s' not in recipe
assert 'FROM --platform=linux/amd64 ${RUNTIME_IMAGE}' in recipe
assert 'COPY ["config/controller.json", "config/controller.json"]' in recipe
report = {'time': datetime.now().astimezone().isoformat(), 'verdict': 'GO',
    'scope': 'Corrected-source staging build only; qualification, production seal and K5/K5b remain pending.',
    'source_commit': release['source_commit'], 'release_sha256': sha(context / 'release.json'),
    'qualified_release_sha256': sha(source / 'release.json'), 'source_files': len(release['source_sha256']),
    'models_verified_from_bytes': True, 'inference_source_unchanged': True,
    'complete_provenance_attached': True, 'producer_metrics_read': False,
    'image_approved': False, 'uploadable': False}
atomic_json(root / 'outputs/handoff/v22/C/v27C-S3-context-v278.json', report)
print(json.dumps(report))
