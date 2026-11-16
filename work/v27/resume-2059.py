"""Mark this resumed v27 session active and print compact private-state inventory."""
import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
bus = root / 'outputs/handoff/v22'
now = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
path = bus / 'V27-NOW.md'
lines = path.read_text().splitlines()
previous = lines[0]
lines[0] = now + ' v27.7 ACTIVE, operations resumed; pause void'
path.write_text('\n'.join(lines) + '\n')
print(json.dumps({'time': now, 'previous': previous, 'prompt_md5': hashlib.md5((root/'research/lifemate/codex-v27-single.md').read_bytes()).hexdigest()}))
claims = json.loads((root/'outputs/handoff/kaggle-claims.json').read_text())
for c in claims['claims']:
    if c.get('status', '').lower() in {'running', 'queued', 'submitted'}:
        print(json.dumps({k: c.get(k) for k in ['account', 'job', 'session', 'status', 'started_at', 'deadline', 'wall_cap_hours']}))
print(json.dumps({'s1b_portal_test': json.loads((bus/'B2A.json').read_text()).get('s1b_portal_test')}))
