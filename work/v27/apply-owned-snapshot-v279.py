"""Apply a retained A-only snapshot without repeating provider reads."""
import argparse
import hashlib
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(repo / 'scripts'))
from kaggle_claims import edit_claims, observe_remote_status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshot', type=Path)
    args = parser.parse_args()
    snapshot = args.snapshot.resolve()
    assert snapshot.is_relative_to(repo / 'work/v27/live-v279-A')
    target = snapshot.parent / 'retained-snapshot-applied.json'
    assert not target.exists(), 'Snapshot already applied; preserve receipt'
    rows = json.loads(snapshot.read_text())
    bus = repo / 'outputs/handoff/v22'
    owned = json.loads((bus / 'LANES.json').read_text())['lanes']['A']['accounts']
    assert {r['account'] for r in rows} == set(owned)
    now = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
    assert all(0 <= (now - datetime.fromisoformat(r['time'])).total_seconds() < 1800 for r in rows)
    claims = repo / 'outputs/handoff/kaggle-claims.json'
    sync, updated, skipped = 'DEFERRED_BUSY_LOCK', [], []
    if not claims.with_name('kaggle-claims.lockdir').exists():
        with edit_claims(claims, timeout=30, handoff=str(bus / 'V27-NOW.md')) as doc:
            other_before = [dict(c) for c in doc['claims'] if c['account'] not in owned]
            for row in rows:
                for item in row['jobs']:
                    claim = next(c for c in doc['claims'] if c['job'] == item['job'])
                    assert claim['account'] == row['account'] and claim['session'] == item['session']
                    at = datetime.fromisoformat(row['time'])
                    previous = claim.get('last_verified_at')
                    if claim['status'] not in {'running', 'queued', 'submitted', 'claimed', 'pushing'} or (previous and datetime.fromisoformat(previous) > at):
                        skipped.append(item['job'])
                        continue
                    observe_remote_status(claim, item['status'], at=at)
                    updated.append(item['job'])
            assert other_before == [c for c in doc['claims'] if c['account'] not in owned]
        sync = 'APPLIED_UNDER_SHARED_HELPER_LOCK'
    path = bus / 'V27-NOW.md'
    lines = path.read_text().splitlines()
    header = lines[:next(i for i, line in enumerate(lines) if line.startswith('| Account'))]
    header[0] = now.isoformat() + ' v27.9 ACTIVE: lane A ship lane; model freeze Mon 18:00, final tar 18:30-21:30; lane B owns public'
    header = [line for line in header if not line.startswith(('Live A-account', 'Idle A accounts:', 'Disk free', 'Retained snapshot'))]
    idle = [r['account'] for r in rows if r['complete'] and not any(j['status'] in {'RUNNING', 'QUEUED'} for j in r['jobs'])]
    header.extend([
        'Live A-account claim/quota snapshot: ' + str(snapshot.relative_to(repo)) + '; bounded owned reads, not launch admission.',
        'Retained snapshot synchronization: ' + sync + '; original lock-timeout log preserved; B claims untouched.',
        'Idle A accounts: ' + (','.join(idle) or 'none') + '; do not duplicate active parity jobs.',
        f'Disk free{shutil.disk_usage(repo).free/2**30:.2f}GiB; floors80/95 for build-export-load; protected archives retained.',
    ])
    table = ['| Account | Latest owned claims | Quota h (VN observation) | Next job / prerequisite |', '|---|---|---:|---|']
    for row in rows:
        jobs = ', '.join(j['job'] + ':' + j['status'] for j in row['jobs']) or ('0' if row['complete'] else 'UNKNOWN')
        quota = f"{row['quota_h']:.3f} ({row['time'][11:16]})" if 'quota_h' in row else 'UNKNOWN'
        next_step = 'Collect/check corrected-source parity at terminal; no duplicate launch'
        if row['account'] in {'acc5', 'acc6'}:
            next_step = 'Collect old-source diagnostic only; cannot qualify VK2 image'
        table.append(f"| {row['account']} | {jobs} | {quota} | {next_step} |")
    path.write_text('\n'.join(header + table) + '\n')
    report = {'time': now.isoformat(), 'snapshot': str(snapshot.relative_to(repo)),
              'snapshot_sha256': hashlib.sha256(snapshot.read_bytes()).hexdigest(),
              'claims_sync': sync, 'updated': updated, 'skipped_newer_or_closed': skipped,
              'provider_requests': 0, 'other_lane_claims_unchanged': True}
    with target.open('x') as stream:
        json.dump(report, stream, indent=2)
        stream.write('\n')
    print(json.dumps(report))


if __name__ == '__main__':
    main()
