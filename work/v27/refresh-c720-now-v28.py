"""Record observed c720 stage without replaying completed work."""
import json
import shutil
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
now = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
path = root / 'outputs/handoff/v22/V27-NOW.md'
text = path.read_text()
build = root / 'outputs/release/v27-g1d-c720/final-build-v279'
stage = 'BUILD_RUNNING_SEALED_C720; existing exec3781; never restart'
if (build / 'image.json').exists():
    stage = 'IMAGE_BUILT_K1_PASS; continue K5/static/CPU3/export/K3/C4 from actual receipts'
text = text.replace(text.splitlines()[0], now + ' v28 ACTIVE: ' + stage + '; single merged session.', 1)
text = text.replace('Next: seal once, separate seal checker; build-c720-v279.py --execute; K1→K5/K5b producer+checker→static→CPU3driver+checker→one export→K3twice→C4→immediate handoff.', 'Seal and separate checker GO11:50; build started11:50:20 in exec3781. Next after build: K5/K5b producer+checker→static→CPU3driver+checker→one export→K3twice→C4→immediate handoff. Never repeat seal/build.')
text = text.replace('No c720 image/archive/C4 approval yet.', 'C720 archive/C4 not approved yet; image stage is recorded above.')
text = text.replace('Disk latest117.39GiB; floors80always/95beforebuild-export-load. No deletion authorized. No Mac model/build active before seal.', f'Disk observed{shutil.disk_usage(root).free / 2**30:.2f}GiB at{now}; floors80always/95beforebuild-export-load. No deletion authorized. Inspect mac-model.lockdir before any model/build/VM change.')
text = text.replace('Reserve for preregistered c720 rescue only; no new candidate jobs', 'Idle; rescues skipped at11:30; no further GPU job authorized')
text = text.replace('Terminal output ready: collect, then independent checker', 'Collected/rawGO; claim closed; never repeat')
path.write_text(text)
claims = json.loads((root / 'outputs/handoff/kaggle-claims.json').read_text())['claims']
active = [{k:c.get(k) for k in ('account','job','session','status')} for c in claims if c['status'].lower() in {'running','queued','submitted'}]
print(json.dumps({'time':now,'stage':stage,'active_claims':active,'free_gib':shutil.disk_usage(root).free/2**30}))
