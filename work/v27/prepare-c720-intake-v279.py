"""Retain the first c720 proposal as an immutable A-owned preparation intent."""
import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
out = root / 'outputs/release/v27-g1d-c720/intake-v279'
assert not out.exists()
proposal_path = root / 'outputs/handoff/v22/LB2A.json'
raw = proposal_path.read_bytes()
proposal = json.loads(raw)
assert proposal['candidate_job'] == 'v27lb-g1d-c720-public-01'
assert proposal['public_score'] == 58.33 and proposal['checkpoint']['sources_seen'] == 720
out.mkdir(parents=True)
(out / 'LB2A.snapshot.json').write_bytes(raw)
record = {
    'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
    'status': 'ROLLING_LEADER_INTENT_AWAIT_SEPARATE_BINDING_CHECK',
    'proposal_sha256': hashlib.sha256(raw).hexdigest(),
    'candidate_job': proposal['candidate_job'], 'export_job': proposal['export_job'],
    'source_commit': 'f616445c4b17ac671406813d2f2d62c985e3b3f4',
    'final_llm_selected': False, 'models_downloaded': False,
    'image_approved': False, 'public_files_handed': False,
}
(out / 'intent.json').write_text(json.dumps(record, indent=2) + '\n')
print(json.dumps(record))
