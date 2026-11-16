"""Record the v26.1 resume without touching sealed evidence or other lanes."""
from datetime import datetime
from pathlib import Path
import fcntl
import hashlib
import json
import shutil
import tomllib

from kaggle_common import atomic_json, load, locked, now

bus = Path('outputs/handoff/v22')
out = Path('outputs/release/v26-s2-pre')
stamp = now().isoformat()
audit = load(out / 'resume-check.json')
for name, pin in audit['protected_files_sha256'].items():
    assert hashlib.sha256(Path(name).read_bytes()).hexdigest() == pin, name
with (out / 'f4-collector.lock').open('a') as handle:
    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    fcntl.flock(handle, fcntl.LOCK_UN)
claims = [c for c in load('outputs/handoff/kaggle-claims.json')['claims']
          if c['session'] in ['V24B', 'V26B']]
assert len(claims) == 17 and all(c['status'] in ['done', 'failed', 'cancelled'] for c in claims)
schedules = []
for path in Path('/Users/bao/.codex/automations').glob('*/automation.toml'):
    doc = tomllib.loads(path.read_text())
    if doc.get('target_thread_id') == '01a1db41-f518-7642-9539-2eacaf3a7588' and doc['status'] == 'ACTIVE':
        schedules.append(doc)
assert len(schedules) == 1 and schedules[0]['rrule'] == 'FREQ=MINUTELY;INTERVAL=15'
accounts = load(out / 'rehearsal/owned-account-summary.json')
previous = audit['time']
gap = (now() - datetime.fromisoformat(previous)).total_seconds() > 1800
entry = {
    'time': stamp, 'status': 'B22_PREPARATION_ACTIVE',
    'blocker': 'B20 final source and GPU proofs require D2B.controller_freeze/default_config due21:00 VN; preparation handoff20:30.',
    'unblocked_action': 'Validate provisional453ae9f1 on S1 source with config routing. Measure a fixed-S1-controller weights swap download/build/archive/load, separate from final qualification.',
    'final_controller_frozen': False, 'B_pause_held': False,
    'D_pause_lifted_receipt': 'D2B.v261_resume', 'owned_idle_accounts': accounts,
    'heartbeat_gap': {'previous': previous, 'current': stamp} if gap else None,
}
with locked(bus / 'B2D.json'):
    doc = load(bus / 'B2D.json')
    doc['v261_B22_preparation'] = entry
    doc['updated_at'] = stamp
    atomic_json(bus / 'B2D.json', doc)
lines = [stamp,
    'v26-B active; S1 per v24-B B11/B12; final image per v26-B',
    'B11/B12 DONE; exact-tar C GO07:36/userhandoff07:40; Sunday organiser result pending.',
    'Current action: B22 weights-swap rehearsal NOW; provisional controller/config integration and tests.',
    'B20 blocked on D2B.controller_freeze/default_config; Dprep20:30/freeze21:00; blocker recorded in B2D.',
    'Owned idle10:18-10:19: acc19 0sessions/17.744h; acc18 0/15.889h and acc20 0/19.140h loaned to A until20:00.',
    'acc19 available; B22 download/build uses Mac, no GPU needed; Proof1/2 require D freeze. acc1 returned to A.',
    'All17 V24B/V26B claims terminal; no live B collector/continuation; F4 lock free; never rerun export launcher.',
    'S1 protected hashes PASS; F4 weights and1262-file dossier verified; no final-source/image/parity claim.',
    'B holds no standing pause. D resumed per D2B.v261_resume; preserve other lanes.',
    'B21 Mon06:00; B22 timing now/by08:00; fallback12:00; selection14:00/latest14:30; no rebuild20:30; tar21:00.',
    'Macfloor80GiB/build95GiB; exactly one active chat15minute schedule; preserve all DONE and sealed archives.',
]
if gap:
    lines.append('heartbeat_gap ' + previous + ' -> ' + stamp)
with locked(bus / 'B-NOW.md'):
    (bus / 'B-NOW.md').write_text('\n'.join(lines) + '\n')
audit.update(entry, previous_NOW_time=previous, current_chat_active_schedules=1,
             B_open_claims=0, B_collectors=0, B_continuations=0, F4_collector_lock='FREE',
             free_gib=shutil.disk_usage(out).free / 2**30, next=entry['unblocked_action'])
atomic_json(out / 'resume-check.json', audit)
with (out / 'STATE.md').open('a') as handle:
    handle.write('\n' + stamp + ': v26.1 R5-9 active. B22 preparation advances now. Provisional controller453ae9f1 integrated over S1 source for config routing tests; actual D freeze remains required for B20 proofs. Fixed-S1-controller weights-swap rehearsal is separate from final qualification. No download timer/build started. Owned accounts idle10:18-10:19; acc18/20 loaned until20:00. One schedule,17 terminal claims, S1 hashes unchanged.\n')
print(json.dumps({'time': stamp, 'heartbeat_gap': gap, 'free_gib': audit['free_gib'], 'schedules': 1}))
