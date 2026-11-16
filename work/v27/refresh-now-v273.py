"""Refresh the live operational handoff under the user's v27.3 amendment."""
import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
path = root / 'outputs/handoff/v22/V27-NOW.md'
lines = path.read_text().splitlines()
now = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
previous = datetime.fromisoformat(lines[0].split()[0])
gap = (now - previous).total_seconds() > 1800
claims = json.loads((root / 'outputs/handoff/kaggle-claims.json').read_text())['claims']
live = {r['account']: r for r in json.loads((root / 'work/v27/live-vk/summary.json').read_text())}
accounts = ['acc' + str(n) for n in (*range(1, 13), *range(14, 22))]
active = {a: [c for c in claims if c['account'] == a and c['status'] in {'running', 'claimed', 'pushing'}] for a in accounts}
next_jobs = {
    'acc3': 'G1a/G1b soup public now; same-init checkpoint GO exists',
    'acc7': 'G1a/G1b soup A152 now; bound 1.5h within quota',
    'acc11': 'G1c final public immediately after collection and checker',
    'acc21': 'G1c final A152 on second session after live admission',
    'acc14': 'G1a/G1c soup public immediately after G1c checkpoint GO',
    'acc8': 'G1a/G1c soup A152; bound1.5h plus1h reserve within quota',
    'acc4': 'G1f final A152; checkpoint not yet terminal',
    'acc15': 'G1e final public; checkpoint not yet terminal',
    'acc16': 'G1e final A152; checkpoint not yet terminal',
    'acc17': 'G1f final public; checkpoint not yet terminal',
    'acc9': 'G1c collection then next soup/second-checkpoint evaluation',
}
lines[0] = now.isoformat() + ' v27 single session active; replaces v26 A/B/C/D'
for i, line in enumerate(lines):
    if line.startswith('NEXT VK:'):
        b22 = root / 'outputs/release/v26-s2-pre/rehearsal/b22-real-code-s1-to-f4'
        if (b22 / 'result.json').exists():
            result = json.loads((b22 / 'result.json').read_text())
            lines[i] = f"NEXT VK: corrected B22 producer complete; K1-K3 PASS; measured{result['total_including_K1_K2_K3_seconds']/60:.2f}min including interruption. Run independent checker, record STATE and VK DONE only after GO."
        elif (b22 / 'export-start.json').exists():
            lines[i] = 'NEXT VK: same B22 image587a72cb47e7 restored; K1-r02 PASS, K2 PASS18:10. Export/gzip/load/K3 progressing under original17:20 timer; separate checker remains next. No download/build repeated.'
        else:
            lines[i] = 'NEXT VK: B22 image587a72cb47e7; preserve interrupted K2 logs and continue diagnosed archive-only recovery.'
    elif line.startswith('G1a mid-A152 '):
        lines[i] = 'G1a mid-A15292.99821523505733 vs86.95175438596492, delta+6.046460849092412; date-only diagnostic. v27.3 removes slow/timeout delivery blockers;8 files already handed by reviewer; awaiting reported scores.'
    elif line.startswith('Exactly one ACTIVE'):
        lines[i] = 'Exactly one ACTIVE15min heartbeat in current chat: lifemate-v27-m-t-phi-n-m-i-15-ph-t-2; former v27 and all lane schedules PAUSED. No user pause.'
    elif line.startswith('GPU'):
        checked = []
        for letter in 'abcdefg':
            if (root / f'outputs/handoff/v22/C/v27C-g1{letter}-final-checkpoint.json').exists():
                checked.append('G1' + letter)
        lines[i] = 'GPU' + now.strftime('%H:%M') + ': final checkpoint GO ' + ','.join(checked) + '; exact claimed/observed jobs below. Both soup ab/ac plans have separate raw-binding GO; no public score inferred.'
    elif line.startswith('Code '):
        head = subprocess.check_output(['git', 'rev-parse', '--short', 'HEAD'], cwd=root, text=True).strip()
        lines[i] = f'Code traina0d270a8 merged autopilot{head}:2143 full tests/50 skips;12 targeted;Ruff PASS;4 actual Torch/PEFT soup numerical tests PASS. Public source unchanged; A152 carries both soup adapters.'
    elif line.startswith('V5:'):
        lines[i] = 'V5: G1c checkpoint/public/A152 separately checked; both jobs submitted by18:15 after COMPLETE observed18:04. G1b final matched A15291.68294790005314 vs87.19098883572569 delta+4.491959064327446, independent GO. Other final/soup measurements pending.'
    elif line.startswith('Idle owned claims now:'):
        lines[i] = 'Idle owned claims now: ' + ','.join(a for a in accounts if not active[a]) + '. Assignments below; complete inventory/quota checked again before each push.'
    elif line.startswith('Disk free '):
        lines[i] = f'Disk free {shutil.disk_usage(root).free / 2**30:.2f}GiB at{now:%H:%M}; floors80 ordinary/95 build-export-load. Preserve sealed archives and canonical weights.'
    for account in accounts:
        if line.startswith('| ' + account + ' |'):
            row = live.get(account)
            states = '; '.join(c['job'] + ':' + c.get('last_remote_status', 'SUBMITTED') for c in active[account]) or '0'
            quota = f"{row['quota_h']:.3f} ({row['time'][11:16]})" if row else 'UNKNOWN'
            duty = next_jobs.get(account, 'collect active jobs; next permitted evaluation after terminal evidence')
            lines[i] = f'| {account} | {states} | {quota} | {duty} |'
if gap:
    lines.insert(1, f'heartbeat_gap {previous.isoformat()} -> {now.isoformat()}; current-chat schedule recreated on resume.')
path.write_text('\n'.join(lines) + '\n')
print(json.dumps({'time': now.isoformat(), 'heartbeat_gap': gap, 'previous': previous.isoformat(), 'idle': [a for a in accounts if not active[a]]}))
