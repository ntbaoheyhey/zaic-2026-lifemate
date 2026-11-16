"""Prepare unchanged VK2 inference source for the checked c720 rolling candidate."""
import copy
import hashlib
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
ship = root / '.worktrees/ship'
sys.path[:0] = [str(ship / 'scripts'), str(ship / 'src')]
from v20_g1_evaluate import verify_files
from v24_release_prepare import overlay, restore
from v26_release_weights import MATCHED

load = lambda p: json.loads(p.read_text())
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
bus = root / 'outputs/handoff/v22'
base = root / 'outputs/release/v27-g1d-c720'
intake = load(bus / 'C/v27C-c720-intake-v279.json')
assert intake['verdict'] == 'GO' and intake['separate_checker']
proposal = load(root / intake['proposal_snapshot'])
assert sha(root / intake['proposal_snapshot']) == intake['proposal_sha256']
prior_dir = root / 'outputs/release/v27-s3/qualification-preparation-v278/source'
prior = load(prior_dir / 'release.json')
prior_check = load(bus / 'C/v27C-S3-parity-plans-v278.json')
assert prior_check['verdict'] == 'GO' and sha(prior_dir / 'release.json') == prior_check['source_release_sha256']
assert prior['source_commit'] == 'f616445c4b17ac671406813d2f2d62c985e3b3f4'
verify_files(prior_dir, prior['source_sha256'])
export_folder = (root / proposal['weights_source']['export_plan']).parent
export_source = load(export_folder / 'source/release.json')
plan_review = load(root / proposal['weights_source']['export_plan_checker'])
assert sha(export_folder / 'source/release.json') == plan_review['source_release_sha256']
work = base / 'source-preparation-v279'
assert not work.exists()
source = work / 'source'
source.mkdir(parents=True)
release = copy.deepcopy(prior)
release.pop('models')
release.pop('weights_export_sha256')
for key in MATCHED:
    release[key] = copy.deepcopy(export_source[key])
release.update(status='source-only', reference_public_sha256=proposal['sha256'],
               reference_status='G1d-c720-scored58.33-exact-reference',
               training_reproduction='c720-specific-complete-dossier-required-before-seal')
for name, pin in release['source_sha256'].items():
    destination = source / name
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(prior_dir / name, destination)
    assert sha(destination) == pin
(source / 'release.json').write_text(json.dumps(release, indent=2) + '\n')
baseline = ship / 'kaggle/jobs/v23b-f5-c1646-wpm-all-public-01/input/p0-plan.zlib'
payload = overlay(source, baseline, sha(baseline))
assert restore(payload, baseline, work / 'roundtrip') == release
verify_files(work / 'roundtrip', release['source_sha256'])
(work / 'payload.json').write_text(json.dumps(payload) + '\n')
record = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
          'status': 'SOURCE_ONLY_PREPARED_AWAIT_SEPARATE_CHECKER',
          'source_commit': release['source_commit'], 'controller_commit': release['controller_commit'],
          'source_release_sha256': sha(source / 'release.json'),
          'intake_checker_sha256': sha(bus / 'C/v27C-c720-intake-v279.json'),
          'source_files': len(release['source_sha256']), 'payload_sha256': sha(work / 'payload.json'),
          'candidate_job': proposal['candidate_job'], 'public_sha256': proposal['sha256'],
          'export_source_sha256': sha(export_folder / 'source/release.json'),
          'models_downloaded': False, 'image_approved': False, 'GPU_launched': False}
(work / 'receipt.json').write_text(json.dumps(record, indent=2) + '\n')
print(json.dumps(record))
