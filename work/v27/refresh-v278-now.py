"""Refresh operational state from current receipts without restoring old policy."""
import hashlib
import json
import shutil
import subprocess
import sys
import tomllib
from datetime import datetime
from pathlib import Path

root=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(root/'scripts'),str(root/'src')]
from autopilot_state import locked
from lifemate.run_io import atomic_json
load=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
bus=root/'outputs/handoff/v22'
stamp=datetime.now().astimezone().isoformat()
source=load(bus/'C/v27C-VK2-source.json')
ship=root/'.worktrees/ship'
commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ship,text=True).strip()
for name,pin in source['source_sha256'].items():
    assert hashlib.sha256(subprocess.check_output(['git','show',commit+':'+name],cwd=ship)).hexdigest()==pin
source_record={'time':stamp,'session':'V27','job':'v27-VK2-source','metric':'VK2-source-committed',
    'source_commit':commit,'verdict':'GO','checker':'outputs/handoff/v22/C/v27C-VK2-source.json',
    'checker_sha256':sha(bus/'C/v27C-VK2-source.json'),'full_tests':2199,'skipped':48,
    'K5_S3':'PENDING','K5b_S3':'PENDING','VK2_done':False}
with locked(bus/'RESULTS.jsonl'):
    rows=[json.loads(x) for x in (bus/'RESULTS.jsonl').read_text().splitlines() if x.strip()]
    if not any(r.get('job')==source_record['job'] and r.get('source_commit')==commit for r in rows):
        with (bus/'RESULTS.jsonl').open('a') as f:
            f.write(json.dumps(source_record)+'\n')
canonical=root/'research/lifemate/tools/check_portal_run.py'
backup=root/'work/v27/check_portal_run.pre-v278.py'
if not backup.exists():
    shutil.copy2(canonical,backup)
shutil.copy2(ship/'scripts/check_portal_run.py',canonical)
active=[]
for p in (Path.home()/'.codex/automations').glob('*/automation.toml'):
    r=tomllib.loads(p.read_text())
    if 'lifemate' in r.get('id','').lower() and r.get('status')=='ACTIVE':
        active.append(r)
assert len(active)==1 and active[0]['target_thread_id']=='01a1df1b-32ac-7f62-8808-0ac898d963eb'
live=load(root/'work/v27/live-vk/summary.json')
assert len(live)==20
claims=load(root/'outputs/handoff/kaggle-claims.json')['claims']
next_jobs={
    'acc1':'G1e02 missing failed-source attachment remains binding NO-GO; preserve existing job; no repeat push',
    'acc2':'S3 corrected-source P50 shard0 attempt02, after exact input access and fresh locked admission',
    'acc3':'S2-pre P50 shard0 after primary S3; no extra unapproved training',
    'acc4':'S3 corrected-source P30 shard0 attempt02, after exact input access and fresh locked admission',
    'acc5':'Preserve prior-source S3 P50 diagnostic; do not use for corrected-source parity',
    'acc6':'Preserve prior-source S3 P30 diagnostic; then S2-pre P50 shard1',
    'acc7':'S3 corrected-source P50 shard1 attempt02',
    'acc8':'Short notebook reserve only; quota3.36h requires cap<=2.36h including reserve',
    'acc9':'Collect/check soup(a,c) public at terminal',
    'acc10':'S3 corrected-source notebook attempt02',
    'acc11':'S2-pre P30 shard0 after primary S3',
    'acc12':'S2-pre P30 shard1 after primary S3',
    'acc14':'S2-pre notebook after primary S3; G1d c1440 public delivery NO-GO',
    'acc15':'S3 corrected-source P30 shard1 attempt02',
    'acc16':'Collect/check G1g-first public at terminal',
    'acc17':'G1g final public reserve; G1f-final public collected/checked delivery NO-GO',
    'acc18':'Collect/check G1d first/final soup public at terminal',
    'acc19':'S3 parity reserve; Proof1-pre317/317 raw checker GO',
    'acc20':'Preserve G1g seed2 training; hard end Mon02:00; soup(d,g) after checkpoint GO',
    'acc21':'G1g final A152 reserve until checkpoint GO'}
idle=[]
table=[]
for r in live:
    jobs=[]
    for c in claims:
        if c.get('account')!=r['account'] or c.get('status') not in {'running','claimed','pushing'}:
            continue
        remote=next((j['status'] for j in r['jobs'] if j['job']==c['job']),c.get('last_remote_status',c['status'].upper()))
        jobs.append(c['job']+':'+remote)
    if not jobs:
        idle.append(r['account'])
    table.append('| '+r['account']+' | '+(', '.join(jobs) or '0')+' | '+f"{r['quota_h']:.3f}"+' ('+r['time'][11:16]+') | '+next_jobs[r['account']]+' |')
lines=[
stamp+' v27.8 ACTIVE, operations resumed; pause void; VK2 before S3 build',
'Authority: codex-v27-single.md v27.8 MD5 cac1e0324873d6ab7b17ba033b6315ee. No user STOP; no helpers/browser.',
'S1b portal FAIL20:55 no regular output; Sunday test used, no logs available, all S1b reminders stopped. K5-original reproduced unknown-field rejection before ReleaseStore in26.4s; exact portal exception remains unknown.',
'VK2 F1-F3 source committed '+commit+';2199 tests/48 skips, Ruff and separate source checker GO. Environment failures continue with explicit unknown-state evidence if no actual hash exists. K5/K5b on S3 pending; VK2 DONE absent.',
'Controller FROZEN21:00:04 C2 GO, generic controller453ae9f1 unchanged; v27.8 permits packaging robustness after freeze. New source parity is mandatory.',
'S3 corrected-source plans attempt02: acc2 P50p0,acc7 P50p1,acc4 P30p0,acc15 P30p1,acc10 notebook. Serialize launchers through completion; preserve old-source acc5/6 diagnostics.',
'S3 weights checker GO, export e8166b27; exact F5 notebook recovered. G1d dossier r03 staged, resource membership/export stage/source-policy checks remain; no S3 build yet.',
'BEST57.65 G1d-first c360 + WPL all5036e4 + recovery/date cap3; replacement>=58.15; final_llm unset. Public budget27/30. G1a/b/c/d/f finals,soup(a,b),G1d c1440 delivery NO-GO; G1f identity86.75079%.',
'§P: matched A152>=parent, counters no worse than scored same-init line, identity<85% to every scored file; max3 files/message/hour. Timing records do not block scoring handoff.',
'Live20-account refresh '+min(r['time'] for r in live)+' to '+max(r['time'] for r in live)+'; claims synchronized; all idle accounts assigned below.',
'Idle accounts: '+','.join(idle)+'. Launch only after source/input checker GO and fresh complete locked inventory/quota admission.',
f"Disk free{shutil.disk_usage(root).free/2**30:.2f}GiB; floors80/95 for build-export-load. Preserve S1/S1b/sealed artifacts; neither is a verified runtime fallback.",
'Exactly one ACTIVE15min current-chat heartbeat:lifemate-v27-m-t-phi-n-m-i-15-ph-t-2; other LifeMate schedules paused.',
'Calendar: VK2 commit/build sourceSun23:30; S3 sealMon04:00/C4GO05:00/hand07:00; S2-pre seal10:00/hand12:00; final select14:00/latest14:30; no rebuild20:30; final tar21:00.',
'| Account | Latest owned claims | Quota h (VN observation) | Next job / prerequisite |',
'|---|---|---:|---|',*table]
with locked(bus/'V27-NOW.md'):
    (bus/'V27-NOW.md').write_text('\n'.join(lines)+'\n')
print(json.dumps({'time':stamp,'source_commit':commit,'active_heartbeats':len(active),'idle':idle,'VK2':'SOURCE_GO_IMAGE_PENDING'}))
