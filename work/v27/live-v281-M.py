"""Refresh lane-A claim status/quota only, preserving lane-B claims."""
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / p) for p in ('scripts', 'src', 'outputs/handoff/v22/A/g1/operations-source-v1')]
from v25_collect import authenticate
from kaggle_claims import edit_claims, observe_remote_status
from lifemate.run_io import atomic_json

def now():
    return datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))

bus = root / 'outputs/handoff/v22'
lanes = json.loads((bus / 'LANES.json').read_text())
owned = lanes['lanes']['M']['accounts']
claims_path = root / 'outputs/handoff/kaggle-claims.json'
claims = json.loads(claims_path.read_text())['claims']
dest = root / 'work/v27/live-v281-M' / now().strftime('%Y%m%dT%H%M%S')
dest.mkdir(parents=True)
rows = []
for account in owned:
    row = {'account': account, 'time': now().isoformat(), 'jobs': []}
    try:
        api = authenticate(root, account)
        quota = api.quota_view().gpu_quota
        row['quota_h'] = (quota.total_time_allowed - quota.time_used - quota.time_reserved).total_seconds()/3600
        for claim in claims:
            if claim.get('account') != account or claim.get('status') not in {'running', 'claimed', 'pushing', 'queued', 'submitted'}:
                continue
            status = str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
            row['jobs'].append({'job':claim['job'],'session':claim['session'],'status':status})
        row['complete'] = True
    except Exception as exc:
        row['error_type'] = type(exc).__name__
        row['http_status'] = getattr(getattr(exc, 'response', None), 'status_code', None)
        row['complete'] = False
    row['time'] = now().isoformat()
    atomic_json(dest / (account + '.json'), row)
    rows.append(row)
    print(json.dumps(row), flush=True)
atomic_json(dest / 'summary.json', rows)
with edit_claims(claims_path, timeout=30, handoff=str(bus/'V27-NOW.md')) as doc:
    for row in rows:
        for item in row['jobs']:
            claim = next(c for c in doc['claims'] if c['job'] == item['job'])
            assert claim['account'] == row['account'] and claim['account'] in owned
            assert claim['session'] == item['session']
            observe_remote_status(claim, item['status'], at=datetime.fromisoformat(row['time']))
path = bus / 'V27-NOW.md'
old = path.read_text().splitlines()
header = old[:next(i for i, line in enumerate(old) if line.startswith('| Account'))]
header[0] = now().isoformat() + ' v28.1 ACTIVE: W4b public/export preparation; c720 PRE-BUILT CANDIDATE; select18:00'
header = [line for line in header if not line.startswith(('Live A-account', 'Idle A accounts:', 'Live M-account', 'Idle M accounts:', 'Disk free'))]
idle = [r['account'] for r in rows if r['complete'] and not any(j['status'] in {'RUNNING','QUEUED'} for j in r['jobs'])]
header.extend([
    'Live M-account claim/quota refresh: ' + str(dest.relative_to(root)) + '; bounded owned-claim queries, not a full launch-admission inventory.',
    'Idle M accounts: ' + (','.join(idle) or 'none') + '; retain capacity for checked swap/export or diagnosed parity repairs; do not duplicate active jobs.',
    f'Disk free{shutil.disk_usage(root).free/2**30:.2f}GiB; floors80/95 for build-export-load; preserve remaining sealed archives/images; scoped prior cleanup complete; no additional deletion authorized.',
])
table = []
for row in rows:
    jobs = ', '.join(j['job']+':'+j['status'] for j in row['jobs']) or ('0' if row['complete'] else 'UNKNOWN')
    quota = f"{row['quota_h']:.3f} ({row['time'][11:16]})" if 'quota_h' in row else 'UNKNOWN'
    nxt = 'W4b public/export or landed-candidate parity; fresh full launch admission required'
    if row['jobs']:
        nxt = 'Collect/check exact launched candidate at terminal; no duplicate launch'
    if any(j['status'] in {'COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED'} for j in row['jobs']):
        nxt = 'Terminal output ready: collect, then independent checker'
    table.append(f"| {row['account']} | {jobs} | {quota} | {nxt} |")
path.write_text('\n'.join(header+['| Account | Latest owned claims | Quota h (VN observation) | Next job / prerequisite |','|---|---|---:|---|']+table)+'\n')
atomic_json(root/'work/v27/live-v281-M/latest.json', {'summary':str((dest/'summary.json').relative_to(root)),'time':now().isoformat()})
print(json.dumps({'snapshot':str(dest.relative_to(root)),'idle_owned':idle,'disk_free_gib':shutil.disk_usage(root).free/2**30}), flush=True)
