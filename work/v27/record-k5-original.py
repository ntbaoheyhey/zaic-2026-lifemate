"""Register the reproduced pre-store failure without claiming a portal traceback."""
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path
root=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(root/'scripts'),str(root/'src')]
from autopilot_state import locked
from lifemate.run_io import atomic_json
bus=root/'outputs/handoff/v22'
report=root/'outputs/release/v27-s1b/K5-original.json'
log=report.parent/'k5-result-original.container.log'
data=json.loads(report.read_text())
assert data['verdict']=='FAIL' and data['exit_code']==1
assert 'ValueError: Audio input contains supervision or unknown fields' in log.read_text()
with locked(bus/'B2A.json'):
    b=json.loads((bus/'B2A.json').read_text())
    b['s1b_portal_test'].update(stdout_available=False,
        root_cause='Reproduced pre-store ValueError: Audio input contains supervision or unknown fields on an unchanged S1b image with a train-derived private-shaped row. The portal supplies no stdout, so its exact exception remains unknown.',
        K5_original=str(report.relative_to(root)),K5_original_sha256=hashlib.sha256(report.read_bytes()).hexdigest())
    atomic_json(bus/'B2A.json',b)
with (root/'research/lifemate/v27-LEARN.md').open('a') as f:
    f.write('- VK2 learn-first21:05: unchanged S1b exact portal command on three train-derived private-shaped rows failed in26.4s with ValueError: Audio input contains supervision or unknown fields before ReleaseStore, leaving no submission.jsonl. User confirms no portal stdout; this reproduces a concrete failure, not the unobserved exact portal exception. Sources: official-guide section10.1, K5-original.json/container log, supplied ensure_submission.py and check_portal_run.py. Gate: production whitelist/split priority/orphan preservation, sample isolation with at most3 worker restarts, fallback regular output; strict qualification retained; unit/full/Ruff then K5/K5b and independent review.' + chr(10))
print(json.dumps({'time':datetime.now().astimezone().isoformat(),'reproduced':'unknown field abort before output','portal_exact_exception':'unknown','K5_original':'FAIL'}))
