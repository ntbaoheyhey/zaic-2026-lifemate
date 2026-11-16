"""Register checked F5 counters as a reference, consuming no public slot."""
import hashlib
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / 'scripts'), str(root / 'src')]
from autopilot_state import locked
from lifemate.run_io import atomic_json

bus = root / 'outputs/handoff/v22'
path = bus / 'C/v27C-F5-matched-reference-public.json'
check = json.loads(path.read_text())
assert check['verdict'] == 'GO' and check['separate_checker'] and not check['producer_metrics_read']
assert hashlib.sha256((root / check['file']).read_bytes()).hexdigest() == check['sha256']
c = check['counters']
line = (f"| [V27] {check['job']} | {check['file']} | {check['sha256']} | {c['empty_then_ask']} | "
        f"{c['read_only_stops']} | {c['spurious_write_proxy']} | {c['samples_over_27_5s_on_t4']} | "
        f"{c['timeouts_at_50s']} | reference | GO reference only | not for submission | {path.relative_to(root)} |")
with locked(bus / 'PUBLIC.md'):
    text = (bus / 'PUBLIC.md').read_text()
    if f"| [V27] {check['job']} |" not in text:
        pos = text.index('\n', text.index('| [V27] v26d-f5-public-recovery-cap1-01 |'))
        text = text[:pos] + '\n' + line + text[pos:]
        (bus / 'PUBLIC.md').write_text(text)
row = {'time': check['time'], 'session': 'V27', 'job': check['job'],
       'metric': 'matched-F5-public-reference', 'verdict': 'GO_REFERENCE_ONLY',
       'sha256': check['sha256'], 'file': check['file'], 'counters': c,
       'checker': str(path.relative_to(root)), 'checker_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
       'public_submission': False, 'public_budget_used': 0}
with locked(bus / 'RESULTS.jsonl'):
    entries = [json.loads(s) for s in (bus / 'RESULTS.jsonl').read_text().splitlines() if s.strip()]
    if not any(r.get('job') == row['job'] and r.get('metric') == row['metric'] for r in entries):
        with (bus / 'RESULTS.jsonl').open('a') as stream:
            stream.write(json.dumps(row) + '\n')
with locked(bus / 'A2B.json'):
    value = json.loads((bus / 'A2B.json').read_text())
    value['v27_F5_matched_public_reference'] = row
    atomic_json(bus / 'A2B.json', value)
print(json.dumps({'job': row['job'], 'recorded_reference_only': True, 'public_budget_used': 0}))
