"""Update live account/state facts without restoring obsolete hardcoded status."""
import hashlib
import json
import shutil
import sys
import tomllib
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / 'scripts'), str(root / 'src')]
from autopilot_state import locked
from lifemate.run_io import atomic_json
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
bus = root / 'outputs/handoff/v22'
stamp = datetime.now().astimezone().isoformat()
live = load(root / 'work/v27/live-vk/summary.json')
assert len(live) == 20
claims = load(root / 'outputs/handoff/kaggle-claims.json')['claims']
active = [tomllib.loads(p.read_text()) for p in (Path.home() / '.codex/automations').glob('lifemate*/automation.toml')]
active = [r for r in active if r.get('status') == 'ACTIVE']
assert len(active) == 1 and active[0]['target_thread_id'] == '01a1df1b-32ac-7f62-8808-0ac898d963eb'
path = bus / 'V27-NOW.md'
old = path.read_text().splitlines()
old_next = {line.split('|')[1].strip(): line.split('|')[4].strip() for line in old if line.startswith('| acc')}
idle, table = [], []
for item in live:
    jobs = []
    for claim in claims:
        if claim.get('account') != item['account'] or claim.get('status') not in {'running', 'claimed', 'pushing'}:
            continue
        observed = next((j['status'] for j in item['jobs'] if j['job'] == claim['job']), claim.get('last_remote_status', claim['status'].upper()))
        jobs.append(claim['job'] + ':' + observed)
    if not jobs:
        idle.append(item['account'])
    nxt = old_next[item['account']]
    if item['account'] == 'acc1' and not jobs:
        nxt = 'G1e02 ERROR collected; no trained checkpoint. G1g/soup(d,g) evaluation reserve pending checked checkpoint; no untested resume transport'
    elif item['account'] == 'acc9' and not jobs:
        nxt = 'Soup(a,c) public checked delivery NO-GO92.90%identity; G1g/soup(d,g) A152 reserve pending checked checkpoint'
    if any(j.startswith(('v27b-s3-', 'v27b-s2pre-')) for j in jobs):
        nxt = 'Collect exact-source parity at terminal; preserve prior-source diagnostics; no duplicate launch'
    table.append('| ' + item['account'] + ' | ' + (', '.join(jobs) or '0') + ' | '
                 + f"{item['quota_h']:.3f} ({item['time'][11:16]})" + ' | ' + nxt + ' |')
header = old[:next(i for i, line in enumerate(old) if line.startswith('| Account'))]
header[0] = stamp + ' v27.8 ACTIVE, operations resumed; pause void; VK2 before S3 build'
for i, line in enumerate(header):
    if line.startswith('Live20-account'):
        header[i] = 'Live20-account refresh ' + min(r['time'] for r in live) + ' to ' + max(r['time'] for r in live) + '; newer launch receipts take precedence.'
    elif line.startswith('Idle accounts:'):
        header[i] = 'Idle accounts: ' + ','.join(idle) + '. Jobs/reserves below; every launch requires fresh complete locked inventory and quota.'
    elif line.startswith('Disk free'):
        header[i] = f"Disk free{shutil.disk_usage(root).free/2**30:.2f}GiB; floors80/95 for build-export-load; preserve S1/S1b/sealed archives."
    elif line.startswith('S3 corrected-source plans'):
        header[i] = 'S3 corrected-source attempt02 all5 submitted21:22-21:27: acc2 P50p0,acc7 P50p1,acc4 P30p0,acc15 P30p1,acc10 notebook. Preserve old-source acc5/6 diagnostics.'
    elif line.startswith('S3 weights checker'):
        dossier = load(bus / 'C/v27C-G1d-dossier.json')
        assert dossier['verdict'] == 'GO'
        header[i] = 'S3 weights GO; G1d dossier independent GO13stages/1959source files; checked attachment ' + dossier['attachment_directory'] + '.'
    elif line.startswith('VK2 F1-F3 source'):
        header[i] = 'VK2 F1-F3 source f616445c4b17ac671406813d2f2d62c985e3b3f4;2199tests/48skips,Ruff,separate source checker GO. Final sealed-image K5/K5b pending; preseal fallback checks below. VK2 DONE absent.'
    elif line.startswith('BEST57.65'):
        header[i] = 'BEST57.65 G1d-first c360+WPL all5036e4+recovery/date cap3; replacement>=58.15; final_llm unset. Budget27/30. G1a/b/c/d/f finals,soups(a,b)/(a,c),G1d c1440 delivery NO-GO; soup(a,c)identity92.9022082%.'
build = root / 'outputs/release/v27-s3/staging-build-v278'
if (build / 'plan.json').exists():
    state = load(build / ('image.json' if (build / 'image.json').exists() else 'plan.json'))
    note = 'S3 staging build: ' + state['status'] + '; context-v278 source f616445c; no seal/upload approval; final K5/K5b and full parity remain mandatory.'
    header = [line for line in header if not line.startswith('S3 staging build:')]
    header.insert(7, note)
preseal = bus / 'C/v27C-S3-preseal-output-contract.json'
if preseal.exists():
    assert load(preseal)['verdict'] == 'GO'
    header = [line for line in header if not line.startswith('S3 preseal output:')]
    header.insert(8, 'S3 preseal output: K5/K5b producer and independent checker PASS; actual untouched train ToolEnv hashes3/3. Qualification-manifest rejection triggered safety net; repeat on sealed final image; VK2 DONE absent.')
access = root / 'work/v27/s2-dependency-access-v278/complete.json'
if access.exists():
    header = [line for line in header if not line.startswith('S2-pre qualification:')]
    queue = [json.loads(s) for s in (root / 'work/v27/s2-launch-queue-v278.log').read_text().splitlines() if s.strip()]
    completed = [row for row in queue if row.get('returncode') == 0]
    assert len(completed) == 5
    header.insert(9, 'S2-pre qualification: all5 corrected-source jobs submitted21:37-21:43; serialized queue completed. Accounts3/19 P50,11/12 P30,14 notebook. Plans/access checker GO; build after S3.')
diagnosis = bus / 'C/v27C-g1e02-diagnosis-v278-r02.json'
if diagnosis.exists():
    d = load(diagnosis)
    assert d['verdict'] == 'DIAGNOSIS_VERIFIED'
    header = [line for line in header if not line.startswith('G1e02 terminal:')]
    header.append('G1e02 terminal: ERROR collected; setup deadline already expired under22:00calendar reserve; no training reached. Missing failed-source attachment independently unresolved. Original14h remainder3991.126965776006s. No repeat push.')
header = [line for line in header if not line.startswith('S3 final operations:')]
header.append('S3 final operations: seal-s3-v278.py --execute -> checker/s3-seal-v278.py -> build-s3-final-v278.py, only after full parity producer/checker GO; check-only confirmed missing-parity block. Final K1-K5/K5b,CPU3,archive/C4 remain.')
header = [line for line in header if not line.startswith('Operational updater:')]
header.append('Operational updater: work/v27/refresh-now-live-v278.py. Do not run older hardcoded refresh-v278-now.py, refresh-v277.py or record-v278.py.')
with locked(path):
    path.write_text(chr(10).join(header + ['| Account | Latest owned claims | Quota h (VN observation) | Next job / prerequisite |', '|---|---|---:|---|'] + table) + chr(10))
row = {'time': stamp, 'session': 'V27', 'job': 'v27-G1d-dossier', 'metric': 'exact-reproduction-dossier-independent',
       'verdict': 'GO', 'checker': 'outputs/handoff/v22/C/v27C-G1d-dossier.json',
       'checker_sha256': sha(bus / 'C/v27C-G1d-dossier.json'), 'training_rerun': False, 'GPU_parity': False}
with locked(bus / 'RESULTS.jsonl'):
    prior = [json.loads(s) for s in (bus / 'RESULTS.jsonl').read_text().splitlines() if s.strip()]
    if not any(r.get('job') == row['job'] and r.get('metric') == row['metric'] for r in prior):
        with (bus / 'RESULTS.jsonl').open('a') as f:
            f.write(json.dumps(row) + chr(10))
print(json.dumps({'time': stamp, 'idle': idle, 'dossier': 'GO', 'active_schedules': 1}))
