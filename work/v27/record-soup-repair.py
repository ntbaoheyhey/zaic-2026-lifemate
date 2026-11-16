"""Preserve and revoke the unused first soup transports before replacement launches."""
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / 'scripts'), str(root / 'src')]
from lifemate.run_io import atomic_json

claims = json.loads((root / 'outputs/handoff/kaggle-claims.json').read_text())['claims']
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
for pair in ('ab', 'ac'):
    jobs = [f'v26a-soup-g1{pair[0]}-g1{pair[1]}-{panel}-01' for panel in ('public', 'a152')]
    assert not any(c['job'] in jobs for c in claims)
    pins = {}
    for job in jobs:
        launch = root / 'outputs/kaggle' / job / 'launch'
        assert not (launch / 'push-attempt.json').exists()
        pins[job] = sha(launch / 'plan.local.json')
    old = root / f'outputs/handoff/v22/C/v27C-soup-{pair}-plans.json'
    target = old.with_name(old.stem + '-revocation.json')
    assert not target.exists()
    atomic_json(target, {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
        'verdict': 'NO-GO', 'revoked_report': str(old.relative_to(root)),
        'revoked_report_sha256': sha(old), 'plan_sha256': pins,
        'reason': 'Standalone public worker came from historical embedded source and lacks v26 public input rebinding. Prior check did not compare standalone worker to measured parent.',
        'GPU_claims_created': 0, 'GPU_push_attempts': 0, 'original_artifacts_preserved': True,
        'replacement_jobs': [job.removesuffix('01') + '02' for job in jobs],
        'required_check': 'Exact byte identity to parent launch/input/public-worker.py in addition to raw checkpoint/source checks.'})
print('REVOKED_UNUSED_ATTEMPT01_TRANSPORTS_NO_GPU_CLAIMS')
