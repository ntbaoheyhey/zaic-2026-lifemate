import hashlib
import json
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

parts = [Path(f'work/c-synth/c26-{part}/sources.jsonl') for part in ('pilot', 'main')]
rows = [json.loads(line) for path in parts for line in path.read_text().splitlines()]
assert len(rows) == 2400 and len({row['id'] for row in rows}) == 2400
out = Path('work/c-synth/c26-combined.jsonl')
assert not out.exists()
out.write_text(''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in rows))
pin = hashlib.sha256(out.read_bytes()).hexdigest()
joined = [row for row in rows if row['meta'].get('condition_kind') == 'observed_trip_booking_join']
cells = Counter((row['meta']['join_case'], row['meta']['known_join_in_history']) for row in joined)
assert len(cells) == 10, cells
receipt = {
    'source': 'C', 'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
    'rows': len(rows), 'sha256': pin,
    'parts': {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in parts},
    'per_family': dict(Counter(row['meta']['family'] for row in rows)),
    'join_case_history_counts': {f'{case}/known={known}': n for (case, known), n in sorted(cells.items())},
    'join_sources': len(joined),
    'positive_joins': sum(bool(row['meta']['condition_decision']) for row in joined),
}
out.with_suffix('.json').write_text(json.dumps(receipt, indent=2) + '\n')
p = Path('outputs/handoff/v22/C/c13-c26-plan.json')
d = json.loads(p.read_text())
d.update(status='STAGING2400', input=str(out), input_sha256=pin, join_coverage=receipt['join_case_history_counts'])
p.write_text(json.dumps(d, indent=2) + '\n')
subprocess.run([sys.executable, 'scripts/c_synth_intake.py', 'stage', '--batch', 'c26', '--input', str(out), '--sha256', pin, '--jobs', '2'], check=True)
