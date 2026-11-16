raise SystemExit('Superseded by v27.9 model-freeze correction; use V27-NOW and README-v279-A-next.md. Historical updater disabled.')
"""Apply the supplied lane-A ownership and calendar without touching lane B."""
import hashlib
import json
import shutil
import tomllib
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
bus = root / 'outputs/handoff/v22'
stamp = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
prompt = root / 'research/lifemate/codex-v27-single.md'
md5 = hashlib.md5(prompt.read_bytes()).hexdigest()
expected = {'version': 'v27.9', 'lanes': {
    'A': {'role': 'ship', 'session_claim_name': 'V27', 'job_prefix': 'v27b-',
          'accounts': ['acc2','acc3','acc4','acc5','acc6','acc7','acc10','acc11','acc12','acc14','acc15','acc19'],
          'now_file': 'outputs/handoff/v22/V27-NOW.md', 'learn': 'research/lifemate/v27-LEARN.md'},
    'B': {'role': 'public+candidates', 'session_claim_name': 'V27LB', 'job_prefix': 'v27lb-',
          'accounts': ['acc1','acc8','acc9','acc16','acc17','acc18','acc20','acc21'],
          'now_file': 'outputs/handoff/v22/V27B-NOW.md', 'learn': 'research/lifemate/v27-LEARN-B.md'}}, 'transfers': []}
lanes_path = bus / 'LANES.json'
if not lanes_path.exists():
    with lanes_path.open('x') as stream:
        json.dump(expected, stream, indent=2)
        stream.write('\n')
lanes = json.loads(lanes_path.read_text())
assert lanes['version'] == expected['version'] and lanes['lanes'] == expected['lanes']
assert lanes['transfers'] == []
owned = set(lanes['lanes']['A']['accounts'])
path = bus / 'V27-NOW.md'
old = path.read_text().splitlines()
previous_time = old[0].split()[0]
header = old[:next(i for i, line in enumerate(old) if line.startswith('| Account'))]
drop = ('Authority:', 'BEST57.65', '§P:', 'Live20-account', 'Idle accounts:',
        'Exactly one ACTIVE', 'Calendar:', 'Operational updater:', 'G1e02 terminal:')
header = [line for line in header[1:] if not line.startswith(drop)]
header.insert(0, stamp + ' v27.9 ACTIVE: lane A ship lane; choice Mon 12:00, freeze Mon 18:00; lane B owns public')
header.insert(1, 'Authority: codex-v27-single.md top [v27.9], MD5 ' + md5 + '; prompt bytes preserved. No user STOP; no helpers/browser.')
header.insert(2, 'LANES ownership verified; reviewer metadata preserved. Only A accounts appear below. LB2A: ' + ('present; inspect before selection.' if (bus / 'LB2A.json').exists() else 'not yet present; retain checked S3 default.'))
header.extend([
    'BEST57.65 G1d-first c360+WPL all5036e4+recovery/date cap3; final_llm unset. Swap only from checked LB2A >=58.15 with scored-run timing <=1 timeout50 and <=70 slow T4, by Mon12:00/latest12:30.',
    'Public files, budget, score recording and all public/A152/soup candidates belong to lane B. Reviewer already handed eight files; A hands Docker tars only.',
    'Exactly one ACTIVE15min lane-A current-chat heartbeat: lifemate-v27-m-t-phi-n-m-i-15-ph-t-2. Lane B heartbeat is separate and untouched.',
    'Calendar §T: Sun22:30 ownership; Sun23:30 VK2 source committed/S3 build started; Mon04:00 S3 seal;06:00 S3 hand;10:00 S2-pre seal/11:00 hand;12:00 choice(latest12:30);16:30 swap parity;17:30 swap C4 GO else S3;18:00 final hand/freeze.',
    'Operational updater: v27.9 lane-A scripts only; all refresh-*-v278.py updaters superseded for ownership/calendar. Existing qualification/seal tools remain usable after inspection.',
])
gap = (datetime.fromisoformat(stamp) - datetime.fromisoformat(previous_time)).total_seconds()
if gap > 1800:
    header.append(f'heartbeat_gap: {previous_time} -> {stamp}; current-chat heartbeat restored.')
for i, line in enumerate(header):
    if line.startswith('Disk free'):
        header[i] = f'Disk free{shutil.disk_usage(root).free/2**30:.2f}GiB; floors80/95 for build-export-load; preserve S1/S1b/sealed archives.'
table = [line for line in old if line.startswith('| acc') and line.split('|')[1].strip() in owned]
path.write_text('\n'.join(header + ['| Account | Latest owned claims | Quota h (VN observation) | Next job / prerequisite |', '|---|---|---:|---|'] + table) + '\n')
claims = json.loads((root / 'outputs/handoff/kaggle-claims.json').read_text())['claims']
active = [{k: c.get(k) for k in ('account','session','job','status','last_remote_status','expected_end','finish_by')} for c in claims if c.get('status') in {'running','claimed','pushing','queued','submitted'}]
schedules = [tomllib.loads(p.read_text()) for p in (Path.home()/'.codex/automations').glob('lifemate*/automation.toml')]
schedules = [{k:s.get(k) for k in ('id','status','target_thread_id')} for s in schedules if s.get('status') == 'ACTIVE']
receipt = {'time':stamp,'prompt_md5':md5,'lanes_verified':True,'active_claims':active,'active_schedules':schedules,'disk_free_gib':shutil.disk_usage(root).free/2**30,'heartbeat_gap_seconds':gap}
(root/'work/v27/resume-v279-A.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt,indent=2))
