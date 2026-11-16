"""Record the separately recomputed delivery policy without duplicating public rows."""
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / 'scripts'), str(root / 'src')]
from autopilot_state import locked
from lifemate.run_io import atomic_json

bus = root / 'outputs/handoff/v22'
records = {}
for p in (bus / 'C').glob('v27C-*-delivery-v273.json'):
    r = json.loads(p.read_text())
    assert r['delivery_policy'] == 'v27.3' and r['producer_numbers_read'] is False
    assert hashlib.sha256((root / r['file']).read_bytes()).hexdigest() == r['sha256']
    records[r['job']] = r
assert len(records) == 10
path = bus / 'PUBLIC.md'
with locked(path):
    lines = path.read_text().splitlines()
    matched = set()
    for i, line in enumerate(lines):
        if not line.startswith('| [V27] '):
            continue
        cells = [c.strip() for c in line.split('|')]
        job = cells[1].removeprefix('[V27] ')
        if job not in records:
            continue
        r = records[job]
        assert cells[3] == r['sha256']
        cells[10] = str(r['A152'].get('delta'))
        cells[11] = r['status'] + ' (v27.3 delivery)'
        cells[13] = r['report']
        lines[i] = '| ' + ' | '.join(cells[1:-1]) + ' |'
        matched.add(job)
    assert matched == records.keys()
    lines = [line for line in lines if not line.startswith('[V27] G1a-mid A152 supplement:')]
    note = '[V27.3] The eight files already handed by the reviewer remain unscored until the user reports scores. Separate raw-file rechecks now grant delivery GO to all eight; timing counts are retained above and grant no ship approval. G1a-mid uses its earlier same-arm passing pilot while exact recovery+date A152 remains pending. The original v27.1 verdicts remain preserved in C; the F4 recovery+date reference remains NO-GO and is not a candidate. No files were handed again.'
    if note not in lines:
        lines.extend(['', note])
    path.write_text('\n'.join(lines) + '\n')
receipt = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
    'policy': 'v27.3', 'rows_updated': len(records), 'public_scores_added': 0,
    'handed_again': False, 'ship_selected': False,
    'checker_reports': {job: r['report'] for job, r in records.items()}}
atomic_json(root / 'work/v27/v273-delivery-record.json', receipt)
print(json.dumps(receipt))
