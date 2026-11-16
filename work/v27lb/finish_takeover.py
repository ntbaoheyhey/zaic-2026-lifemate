"""Record takeover, confirmed budget, and a hash-bound historical leaderboard."""
import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import tomllib

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).parent
BUS = ROOT / 'outputs/handoff/v22'
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
stamp = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
auto = tomllib.loads((Path.home() / '.codex/automations/lifemate-v27-lane-b/automation.toml').read_text())
assert auto['status'] == 'ACTIVE' and auto['rrule'] == 'FREQ=MINUTELY;INTERVAL=15'
for path in (Path.home() / '.codex/automations').glob('*/automation.toml'):
    row = tomllib.loads(path.read_text())
    assert not (row.get('target_thread_id') == auto['target_thread_id'] and row.get('status') == 'ACTIVE' and row['id'] != auto['id'])
live = load(HERE / 'live/summary.json')
assert len(live) == 8 and all('quota_h' in r and 'error' not in r for r in live)
assert (BUS / 'PUBLIC-BUDGET.md').read_text().startswith('Sun left 12 / 12 | Mon left 20 / 20')
ac_job = 'v26a-soup-g1a-g1c-public-02'
ac = ROOT / 'outputs/public/v27.9-nop-ngay/04-soup-g1a-g1c.jsonl'
ac_receipt = load(BUS / ('C/v27C-' + ac_job + '-delivery-v277.json'))
assert ac_receipt['verdict'] == 'GO'
assert sha(ac) == sha(ROOT / ac_receipt['file']) == '786d71965bd0a4e61381ec3e64604cbdc74bc801aafb78058524207d5f156422'
claims = load(ROOT / 'outputs/handoff/kaggle-claims.json')['claims']
assert next(c for c in claims if c['job'] == ac_job)['status'] == 'done'
g1e = load(BUS / 'C/v27C-g1e02-diagnosis-v278-r02.json')
assert g1e['final_checkpoint_verdict'] == 'NO-GO' and g1e['new_training_checkpoints'] == 0
assert next(c for c in claims if c['job'] == 'v26a-g1e-final-02')['status'] == 'failed'
for item, reason in [('B0', 'Live8-account table and single active heartbeat verified'),
                     ('B3-soup-ac', 'Delivered copy hash equals collected checked public file; claim already done'),
                     ('B3-g1e', 'Binding NO-GO, no trained continuation and no tested resume path before cutoff; closed, no retry')]:
    (BUS / ('v27lb-' + item + '.done')).write_text(json.dumps({'time': stamp, 'item': item, 'result': reason}) + '\n')
base_record = load(ROOT / 'outputs/public/v26a-g1d-first-public-01.score.json')
base = {r['id']: r['state_hash'] for r in map(json.loads, (ROOT / base_record['file']).read_text().splitlines())}
assert len(base) == 634
score_rows = {}
for path in (ROOT / 'outputs/public').rglob('*.score.json'):
    row = load(path)
    if isinstance(row.get('public_score'), (int, float)) and row.get('file') and row.get('sha256'):
        score_rows[row['sha256']] = row
for result_path in (ROOT / 'outputs/handoff/v20/RESULTS.jsonl', BUS / 'RESULTS.jsonl'):
    for line in result_path.read_text().splitlines():
        row = json.loads(line)
        value = row.get('public_score', row.get('value'))
        if row.get('metric') == 'public' and isinstance(value, (int, float)) and row.get('sha256'):
            row['public_score'] = value
            score_rows.setdefault(row['sha256'], row)
needed = {pin for pin, row in score_rows.items() if not row.get('file')}
for path in (ROOT / 'outputs/public').rglob('*.jsonl'):
    if not needed:
        break
    if path.name.endswith('.traces.jsonl'):
        continue
    pin = sha(path)
    if pin in needed:
        score_rows[pin]['file'] = str(path.relative_to(ROOT))
        needed.remove(pin)
table = ['## Leaderboard',
         'All located structured public-score records, ranked by user-reported score. Unknown historical metrics stay unknown; they do not pass the timing gate.',
         '| Scored job | Public | Delta vs57.65 | State identity to G1d-first | Timeouts50 | T4>27.5 | A152 delta | Init line | Timing eligible |',
         '|---|---:|---:|---:|---:|---:|---:|---|---|']
for pin, row in sorted(score_rows.items(), key=lambda kv: -kv[1]['public_score']):
    path = ROOT / row['file'] if row.get('file') else None
    identity = 'unknown'
    if path and path.exists():
        assert sha(path) == pin
        data = {r['id']: r for r in map(json.loads, path.read_text().splitlines())}
        assert data.keys() == base.keys()
        identity = f"{sum(data[k]['state_hash'] == base[k] for k in base) * 100 / 634:.4f}%"
    job = row.get('job', Path(row.get('file', 'unknown')).stem)
    line = 'F5-init' if any(s in job.lower() for s in ('f5', 'g1d', 'g1g')) else ('F4-init' if any(s in job.lower() for s in ('f4', 'g1a', 'g1b', 'g1c', 'g1f')) else 'historical')
    timeout, slow = row.get('timeouts_at_50s'), row.get('T4_samples_over_27_5s')
    delta = None
    delivery = list((BUS / 'C').glob('v27C-' + job + '-delivery-*.json'))
    if delivery:
        receipt = load(max(delivery))
        counts = receipt.get('counters', receipt.get('counts', {}))
        timeout = counts.get('timeouts_at_50s', timeout)
        slow = counts.get('samples_over_27_5s_on_t4', slow)
        if isinstance(receipt.get('A152'), dict):
            delta = receipt['A152'].get('delta')
    timing = 'unknown' if timeout is None or slow is None else ('yes' if timeout <= 1 and slow <= 70 else 'no')
    table.append(f"| {job} | {row['public_score']:.2f} | {row['public_score'] - 57.65:+.2f} | {identity} | {timeout if timeout is not None else 'unknown'} | {slow if slow is not None else 'unknown'} | {delta if delta is not None else 'unknown'} | {line} | {timing} |")
old = (BUS / 'V27B-NOW.md').read_text().splitlines()
live_lines = old[old.index('## Live owned accounts'):]
lines = [stamp + ' v27.9 lane B ACTIVE',
         'Authority: codex-v27-B.md MD5 2a955ee155372d835a86f89fe36c3d20. R0/B0 complete.',
         'Choice Mon16Nov12:00 VN (latest12:30); freeze18:00. BEST57.65 G1d-first; swap>=58.15 plus binding/timing GO.',
         'Heartbeat lifemate-v27-lane-b ACTIVE15min, exactly one in this chat. Separate codex/v27-lb at8c0853b8; main ref absent, shared checkout preserved.',
         'Sun12/12, Mon20/20. User explicitly confirmed none of reviewer01–08 submitted; will identify later submissions. No repeat handoff/request.',
         'B1 selection learning complete; no eligible new score, LB2A.json intentionally absent until a qualifying score or final noon decision.',
         'B2 source-only preparation: G1d-final(acc1) and soupG1a/G1b(acc21); independent export-plan checker pending. No GPU export launched yet.',
         'B3 soup(a,c) delivered hash verified, claim alreadydone. G1e CLOSED: bindingNO-GO, no trained resume, no tested path; no retry.',
         'B3 three inherited claims retain original V27 session on B-owned accounts; collect at terminal with existing helper under original session.',
         'B4 after tonight scores: same-init G1d-first/c1440 and G1d/G1g soups need separately tested narrow B-local helper extension; no new training/data.',
         'A2LB.json absent at takeover. Loans only via owner transfer; other idle accounts held for B5 loan while score/checkpoint-dependent work is unavailable.',
         *table, *live_lines]
(BUS / 'V27B-NOW.md').write_text('\n'.join(lines) + '\n')
with (BUS / 'PUBLIC.md').open('a') as stream:
    stream.write(f'\n[V27B] {stamp}: user confirms none of reviewer01–08 submitted; they will identify later submissions. Sun12/12, Mon20/20; no new scores.\n')
print(json.dumps({'B0': 'DONE', 'scored_files_recorded': len(score_rows), 'soup_ac_hash_verified': True,
                  'G1e': 'CLOSED', 'heartbeat': auto['id']}))
