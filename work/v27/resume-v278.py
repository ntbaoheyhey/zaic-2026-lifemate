import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
now = datetime.now().astimezone().isoformat()
p = root / 'outputs/handoff/v22/V27-NOW.md'
lines = p.read_text().splitlines()
lines[0] = now + ' v27.8 ACTIVE, operations resumed; pause void; VK2 before S3 build'
p.write_text('\n'.join(lines) + '\n')
claims = json.loads((root / 'outputs/handoff/kaggle-claims.json').read_text())['claims']
active = [{k: c.get(k) for k in ('account', 'job', 'status', 'session')}
          for c in claims if c.get('session') in {'V26A', 'V26B', 'V26D', 'V27'}
          and c.get('status', '').lower() in {'running', 'queued', 'submitted', 'claimed', 'pushing'}]
print(json.dumps({'time': now, 'md5': hashlib.md5((root / 'research/lifemate/codex-v27-single.md').read_bytes()).hexdigest(),
                  'disk_free_gib': shutil.disk_usage(root).free / 2**30, 'active_claims': active}, indent=2))
