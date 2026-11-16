"""Refresh only lane B's live account status and quota, without claim edits."""
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / p) for p in (
    'outputs/handoff/v22/A/g1/operations-source-v1', 'scripts', 'src')]
from v25_collect import authenticate

BUS = ROOT / 'outputs/handoff/v22'
OUT = Path(__file__).parent / 'live'
OUT.mkdir(exist_ok=True)
OWNED = ['acc1', 'acc8', 'acc9', 'acc16', 'acc17', 'acc18', 'acc20', 'acc21']
lanes = json.loads((BUS / 'LANES.json').read_text())
assert lanes['lanes']['B']['accounts'] == OWNED
claims = json.loads((ROOT / 'outputs/handoff/kaggle-claims.json').read_text())['claims']
rows = []
for account in OWNED:
    row = {'account': account, 'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()}
    try:
        api = authenticate(ROOT, account)
        quota = api.quota_view().gpu_quota
        row['quota_h'] = (quota.total_time_allowed - quota.time_used - quota.time_reserved).total_seconds() / 3600
        row['jobs'] = []
        for claim in claims:
            if claim.get('account') != account:
                continue
            if claim.get('status') not in {'running', 'claimed', 'pushing'} and claim['job'] not in {
                'v26a-g1e-final-02', 'v26a-soup-g1a-g1c-public-02'}:
                continue
            status = str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
            row['jobs'].append({'job': claim['job'], 'session': claim['session'],
                                'claim_status': claim['status'], 'status': status})
    except Exception as error:  # noqa: BLE001 -- isolate and record each account's API failure
        row['error_type'] = type(error).__name__
        row['error'] = str(error)[:200]
    (OUT / (account + '.json')).write_text(json.dumps(row, indent=2) + '\n')
    rows.append(row)
    print(json.dumps(row), flush=True)
(OUT / 'summary.json').write_text(json.dumps(rows, indent=2) + '\n')
now_path = BUS / 'V27B-NOW.md'
lines = now_path.read_text().splitlines()
lines[0] = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat() + ' v27.9 lane B ACTIVE'
marker = '## Live owned accounts'
if marker in lines:
    lines = lines[:lines.index(marker)]
actions = {
    'acc1': 'Held for B5 loan; G1d-final export collected/metadata checker GO. G1e remains CLOSED; do not repeat.',
    'acc8': 'Held for B5 loan; first/c1440 A152/public collected and raw checks complete. File13 held at98.265percent identity; never repeat completed stages.',
    'acc9': 'Held for B5 loan;3.894h does not cover3h physical A152 cap plus1h reserve.',
    'acc16': 'Held for B5 loan; c720 public58.33 checked and proposed inLB2A. Export handled onacc21; never replay measurement/handoff. First/c1440 remains held.',
    'acc17': 'c720 A152 collected/done; raw checker GO92.521930. Held for B5 loan; below3physical GPUh+1reserve. c1440 export checked.',
    'acc18': 'Held for B5 loan; file14 scored57.53, below stronger parent57.65; weighted soup remains closed.',
    'acc20': 'Held for B5 loan; file17 scored57.89, third timing-eligible. Preserve reserve export plan; G1g-final remains closed.',
    'acc21': 'Held for B5 loan; c720 export COMPLETE/metadataGO, five A readers checkedGO. No repeated export/access stage or weights download.',
}
lines += [marker, f'Live disk free {shutil.disk_usage(ROOT).free / 2**30:.2f} GiB; no large writes below 95 GiB.',
          '| Account | Live status | Quota h | Observed VN | Next authorized action |',
          '|---|---|---:|---|---|']
for row in rows:
    status = ', '.join(j['job'] + ':' + j['status'] for j in row.get('jobs', [])) or 'No active shared claim'
    if 'error' in row:
        status += '; REFRESH ERROR ' + row['error_type']
    lines.append(f"| {row['account']} | {status} | {row.get('quota_h', 0):.3f} | {row['time'][11:19]} | {actions[row['account']]} |")
now_path.write_text('\n'.join(lines) + '\n')
