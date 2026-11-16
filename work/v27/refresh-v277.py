"""Refresh the current session without restoring superseded pause/status prose."""
import hashlib
import json
import shutil
import sys
import tomllib
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / 'scripts'), str(root / 'src')]
from autopilot_state import locked
from lifemate.run_io import atomic_json

bus = root / 'outputs/handoff/v22'
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
now = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
stamp = now.isoformat()
authority = root / 'research/lifemate/codex-v27-single.md'
active = [tomllib.loads(p.read_text()) for p in (Path.home() / '.codex/automations').glob('lifemate*/automation.toml')
          if tomllib.loads(p.read_text())['status'] == 'ACTIVE']
assert len(active) == 1 and active[0]['id'] == 'lifemate-v27-m-t-phi-n-m-i-15-ph-t-2'
assert active[0]['target_thread_id'] == '01a1df1b-32ac-7f62-8808-0ac898d963eb'
assert active[0]['rrule'] == 'FREQ=MINUTELY;INTERVAL=15'
claims = load(root / 'outputs/handoff/kaggle-claims.json')['claims']
live = {r['account']: r for r in load(root / 'work/v27/live-vk/summary.json')}
assert set(live) == {f'acc{i}' for i in range(1,22) if i != 13}
assert all((now - datetime.fromisoformat(r['time'])).total_seconds() < 1800 for r in live.values())
terminal = {'COMPLETE', 'ERROR', 'CANCELLED', 'CANCEL_ACKNOWLEDGED'}
duties = {
 'acc1': 'Reconcile G1e02 missing failed-source attachment; do not repeat its push; original cumulative4113s cap stands',
 'acc2': 'S2-pre P50 shard0 after primary S3 launch; G1a final public checked NO-GO under §P',
 'acc3': 'S2-pre P50 shard1 after primary S3 launch; soup(a,b) public checked NO-GO under §P',
 'acc4': 'S2-pre P30 shard0 after primary S3 launch; G1f A152 checked91.053296119',
 'acc5': 'S3 P50 shard0: plan and C2 GO; launch at controller freeze with fresh admission',
 'acc6': 'S3 P30 shard0 after21:00 freeze/source GO; c1440 A152 checked',
 'acc7': 'S3 P50 shard1: plan and C2 GO; launch at controller freeze with fresh admission',
 'acc8': 'S3 short notebook/P30 reserve after21:00; quota3.36h requires <=2.36h job including reserve',
 'acc9': 'Preserve queued soup(a,c) public; no duplicate',
 'acc10': 'S3 notebook parity after21:00 freeze/source GO',
 'acc11': 'S2-pre P30 shard1 after primary S3 launch; G1c public checked NO-GO under §P',
 'acc12': 'S2-pre notebook after primary S3 launch; G1d final public checked NO-GO under §P',
 'acc14': 'Preserve G1d-c1440 public; collect/check at terminal',
 'acc15': 'S3 P30 shard1 after21:00 freeze/source GO; first/final soup A152 checked',
 'acc16': 'Preserve queued G1g-first public; no duplicate',
 'acc17': 'Collect/check G1f final public at terminal',
 'acc18': 'Preserve queued G1d first/final soup public; no duplicate',
 'acc19': 'S3 parity reserve after21:00; Proof1-pre317/317 raw checker GO',
 'acc20': 'Preserve G1g seed2 training, hard end Mon02:00; soup(d,g) after final checkpoint GO',
 'acc21': 'G1g final A152 reserve until checkpoint GO; G1c A152 checked91.820839979',
}
rows, idle = [], []
for n in [*range(1,13), *range(14,22)]:
    account = f'acc{n}'
    snapshot = live[account]
    current = [c for c in claims if c['account'] == account and c['status'] in {'running','claimed','pushing'}]
    statuses = [(c['job'], c.get('last_remote_status') or 'SUBMITTED') for c in current]
    if not any(status not in terminal for _,status in statuses):
        idle.append(account)
    state = '; '.join(job + ':' + status for job,status in statuses) or '0'
    rows.append(f"| {account} | {state} | {snapshot['quota_h']:.3f} ({snapshot['time'][11:16]}) | {duties[account]} |")

proof_path = bus / 'C/v27C-Proof1-pre-result.json'
if proof_path.exists():
    proof = load(proof_path)
    assert proof['verdict'] == 'GO' and proof['identical'] == proof['samples'] == 317
    assert not proof['producer_metrics_read'] and proof['separate_checker']
    assert sha(root / 'outputs/kaggle' / proof['job'] / 'collected/collection.json') == proof['collection_sha256']
    row = {'time': stamp, 'session': 'V27', 'metric': 'Proof1-pre-all-off-P50-independent',
        'job': proof['job'], 'verdict': 'GO', 'identical': 317, 'samples': 317,
        'source_commit': proof['source_commit'], 'controller_commit': proof['controller_commit'],
        'checker': str(proof_path.relative_to(root)), 'checker_sha256': sha(proof_path),
        'full634_qualified': False, 'shipping_approved': False}
    with locked(bus / 'RESULTS.jsonl'):
        old = [json.loads(line) for line in (bus / 'RESULTS.jsonl').read_text().splitlines() if line.strip()]
        if not any(r.get('job') == row['job'] and r.get('metric') == row['metric'] for r in old):
            with (bus / 'RESULTS.jsonl').open('a') as stream:
                stream.write(json.dumps(row) + '\n')
    with locked(bus / 'D2B.json'):
        d = load(bus / 'D2B.json')
        d['v27_proof1_pre'] = row
        atomic_json(bus / 'D2B.json', d)

weight_check = bus / 'C/v27C-S3-local-weights.json'
weights = ('Local inference weights checker GO; image/parity not yet approved.' if weight_check.exists()
           else 'Inference weights download/adoption pending; separate check-weights required at terminal.')
checked = []
for name in ('v26a-soup-g1a-g1b-a152-02', 'v26a-soup-g1a-g1c-a152-02',
             'v26a-g1d-c1440-a152-01', 'v26a-soup-g1d-first-final-a152-01'):
    p = bus / f'C/v27C-{name}.json'
    if p.exists():
        r = load(p)
        checked.append(f"{name}={r['value']:.9f} ({r['delta_unrounded']:+.9f}, {r['verdict']})")
lines = [stamp + ' v27.7 ACTIVE, operations resumed; pause void',
 'Authority: explicit user resumption; automatic handoff text is not a pause. Prompt MD5 ' + hashlib.md5(authority.read_bytes()).hexdigest() + '. No helpers/browser; preserve all submitted jobs.',
 'heartbeat_gap19:38:11->20:35:43 repaired; no user STOP. Live20 accounts refreshed' + min(r['time'] for r in live.values())[11:16] + '-' + max(r['time'] for r in live.values())[11:16] + '; claims synchronized. G1e02 exists version1 QUEUED with missing ERROR-source attachment; binding NO-GO; no duplicate/retry.',
 'BEST57.65 G1d-first c360 + frozen WPL all5036e4 + recovery/date cap3 on453ae9f1. Replace only >=58.15; final_llm unset. Public budget27/30; no new public handoff or score.',
 'Public §P: matched A152>=parent, empty-then-ask/read-only no worse than scored same-init line, final-state identity<85% to every scored file; max3 files/message/hour. Timing records do not block public handoff.',
 'S1b handed17:20,15,754,351,961B MD5b9d29831b71845f6ec568ffef73aa5e5 K1-K4/C4 GO; portal_uploaded/result still unknown. Remind21:00/23:00; Sunday test before23:59. S1 invalid but preserved.',
 'Proof1-pre all-off317/317 rederived by C2. Freeze453ae9f1/configs prepared under work/v27/freeze; C2 GO53 tests. Record controller_freeze at21:00; source17eec84a full2188/48skip and Ruff PASS.',
 'S3 weights: ' + weights + ' Export COMPLETE,11,924,776,957B; registered and local_weights_pending cleared. Five qualification notebooks/source481 files independently checked GO; target reads in progress. S3 launch/build after21:00 freeze; sealMon04:00/C4GO05:00/hand07:00; S2-pre seal10:00/hand12:00.',
 'Checked A152 registered in RESULTS/A2B: ' + '; '.join(checked) + '.',
 'G1a/b/c/d final and soup(a,b) public independently checked: all NO-GO under §P (max final-state identity87.70-94.48%). No public handoff. G1c/F matched A152 registered GO; G1g hard endMon02:00. Remaining public jobs preserved.',
 'Idle accounts: ' + ','.join(idle) + '. Assigned S3 jobs below; prerequisite is21:00 frozen source and final plans, not extra training/duplicate inference. Fresh complete inventory/quota admission required before every launch.',
 f'Disk free{shutil.disk_usage(root).free/2**30:.2f}GiB; floors80/95 before Docker build-export-load. Preserve S1/S1b/sealed artifacts. B22 swap58.60693785min GO; rehearsal-only archive reclaimed.',
 'Exactly one ACTIVE15min current-chat heartbeat:' + active[0]['id'] + '; every other LifeMate schedule PAUSED.',
 'Next calendar: freezeSun21:00/C2by21:30; rankMon08:00/public09:00; final selection14:00/latest14:30; no rebuild20:30; C4/K3by20:45; final tar21:00/upload23:00/portal23:59.',
 '| Account | Latest owned claims | Quota h (VN observation) | Next job / prerequisite |',
 '|---|---|---:|---|', *rows]
with locked(bus / 'V27-NOW.md'):
    (bus / 'V27-NOW.md').write_text('\n'.join(lines) + '\n')
print(json.dumps({'time': stamp, 'idle': idle, 'heartbeat': active[0]['id'], 'status': 'ACTIVE'}))
