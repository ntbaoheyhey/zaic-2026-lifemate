"""Independently decode the c720 source-only transport and freeze bindings."""
import base64
import hashlib
import json
import zlib
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[3]
bus = root / 'outputs/handoff/v22'
work = root / 'outputs/release/v27-g1d-c720/source-preparation-v279'
target = bus / 'C/v27C-c720-source-v279.json'
load = lambda p: json.loads(p.read_text())
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
assert not target.exists()
release = load(work / 'source/release.json')
intake = load(bus / 'C/v27C-c720-intake-v279.json')
proposal = load(root / intake['proposal_snapshot'])
prior_path = root / 'outputs/release/v27-s3/qualification-preparation-v278/source/release.json'
prior = load(prior_path)
assert sha(prior_path) == load(bus / 'C/v27C-S3-parity-plans-v278.json')['source_release_sha256']
assert release['status'] == 'source-only' and 'models' not in release and 'weights_export_sha256' not in release
assert release['source_commit'] == prior['source_commit'] == 'f616445c4b17ac671406813d2f2d62c985e3b3f4'
assert release['controller_commit'] == proposal['controller_commit']
assert release['source_sha256'] == prior['source_sha256']
export_source_path = (root / proposal['weights_source']['export_plan']).parent / 'source/release.json'
export_source = load(export_source_path)
assert sha(export_source_path) == load(root / proposal['weights_source']['export_plan_checker'])['source_release_sha256']
assert release['checkpoint_spec_sha256'] == export_source['checkpoint_spec_sha256']
assert release['reference_public_sha256'] == proposal['sha256'] == intake['public_sha256']
payload = load(work / 'payload.json')
packed = root / '.worktrees/ship/kaggle/jobs/v23b-f5-c1646-wpm-all-public-01/input/p0-plan.zlib'
assert sha(packed) == payload['baseline_plan_sha256']
baseline = json.loads(zlib.decompress(packed.read_bytes()))
assert payload['release'].encode() == (work / 'source/release.json').read_bytes()
for name, pin in release['source_sha256'].items():
    assert not Path(name).is_absolute() and '..' not in Path(name).parts
    raw = payload['overrides'][name].encode() if name in payload['overrides'] else base64.b64decode(baseline['files'][name.removeprefix('package/')], validate=True)
    assert hashlib.sha256(raw).hexdigest() == pin
    assert raw == (work / 'source' / name).read_bytes() == (work / 'roundtrip' / name).read_bytes()
vk2 = load(bus / 'C/v27C-VK2-source.json')
assert vk2['verdict'] == 'GO'
for name, pin in vk2['source_sha256'].items():
    if not name.startswith('tests/'):
        assert release['source_sha256']['package/' + name] == pin
config = load(work / 'source/config/controller.json')
assert config == load(root / 'work/v27/freeze/G1.json')
assert config['flags'] == {key: proposal['config'][key] for key in config['flags']}
assert config['max_recovery_calls'] == proposal['config']['max_recovery_calls'] == 3
record = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
          'verdict': 'GO', 'separate_checker': True,
          'scope': 'Unchanged VK2 source/config and candidate transport only; no bound exported models, launch plans, parity or image approval.',
          'source_release_sha256': sha(work / 'source/release.json'),
          'source_commit': release['source_commit'], 'controller_commit': release['controller_commit'],
          'source_files_independently_decoded': len(release['source_sha256']),
          'payload_sha256': sha(work / 'payload.json'), 'preparation_receipt_sha256': sha(work / 'receipt.json'),
          'intake_checker_sha256': sha(bus / 'C/v27C-c720-intake-v279.json'),
          'VK2_source_checker_sha256': sha(bus / 'C/v27C-VK2-source.json'),
          'inference_bytes_changed': False, 'models_downloaded': False, 'GPU_launched': False,
          'parity_approved': False, 'image_approved': False, 'final_llm_selected': False}
target.write_text(json.dumps(record, indent=2) + '\n')
print(json.dumps({'receipt': str(target.relative_to(root)), 'verdict': 'GO',
                  'source_files': record['source_files_independently_decoded']}))
