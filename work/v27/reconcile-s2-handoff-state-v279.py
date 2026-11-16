"""Preserve stale state, then reconcile A-owned documentation after handoff GO."""
import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[2]
bus = repo / 'outputs/handoff/v22'
load = lambda path: json.loads(path.read_text())
sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
now = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
c4_path = bus / 'C/v27C-S2-final-v279.json'
c4 = load(c4_path)
review_path = bus / 'C/v27C-S2-handoff-v279.json'
review = load(review_path)
assert review['verdict'] == 'GO' and review['separate_checker']
assert review['C4_sha256'] == sha(c4_path)
assert not load(bus / 'A2B.json').get('final_llm')
assert not (bus / 'LB2A.json').exists(), 'Review new leader before state reconciliation'
assert (repo / c4['archive']).stat().st_size == c4['bytes']
snapshot_path = repo / load(repo / 'work/v27/live-v279-A/latest.json')['summary']
snapshot = load(snapshot_path)
assert all(row['complete'] and not row['jobs'] and 0 <= (now - datetime.fromisoformat(row['time'])).total_seconds() < 1800 for row in snapshot)
now_path = bus / 'V27-NOW.md'
readme_path = repo / 'work/v27/README-v279-A-next.md'
backup = repo / 'work/v27' / ('state-before-s2-handoff-' + now.strftime('%Y%m%dT%H%M%S'))
backup.mkdir()
for path in (now_path, readme_path):
    (backup / path.name).write_bytes(path.read_bytes())
table = now_path.read_text().split('| Account', 1)[1]
free = shutil.disk_usage(repo).free / 2**30
assert free >= 80
lines = [
    now.isoformat() + ' v27.9 ACTIVE: lane A ship lane; model freeze Mon 18:00, final tar 18:30-21:30; lane B owns public',
    'Authority: codex-v27-single.md top [v27.9]/sections L/2/T; MD5 d39bdb954c184ad13b90953651b429c0. Prompt bytes preserved.',
    'LANES ownership verified; only A accounts below. LB2A absent at' + now.strftime('%H:%M') + '; final_llm unset until18:00.',
    'Current S2 production stage: S2_FALLBACK_READY_C4_GO; independent C4 GO05:20:31 on exact tar, separate handoff checker GO; final_llm remains unset.',
    'S2 archive: ' + c4['archive'] + ';15755159447bytes;MD5 ' + c4['md5'] + ';SHA256 ' + c4['sha256'] + '.',
    'S2 image: ' + c4['image_id'] + '; sealed release ' + c4['release_sha256'] + '.',
    'S2 stack: F4-final alpha1+frozen W-PL all5036e4; controller453ae9f1 recovery-only cap3; exact-stack P50 reference public55.62. Production30s output unscored; RTX5090 not measured.',
    'S2 qualification: P50 634/634, P30 587 identical+47 verified deadline prefixes/0 unexplained, notebook317/317;0 timeout50/48 slowT4. K1-K5/K5b producer/checker PASS; both K3 PASS.',
    'S2 CPU3 completed:3/3 real offline samples,9 ToolEnv calls independently replayed; exact image/read-only input/restored VM checked. All local S2 sessions exited; do not poll or replay.',
    'S2 archive review complete:29layers,1747source/16model pins match;840/840 content matches resolved,0 unresolved,no manual exception; conservative parameters5954729216.',
    'S2 import checker schema repair: original failure/log retained; exact config supplement separately checked15 cases; s2-k3-postload-v279-r02.py verified existing successful load without replay. s2-content-v279r.py and s2-final-v279r.py completed GO.',
    'S2 handoff: SUBMIT.md and fallback-handoff-ready-v279.json checked by C/v27C-S2-handoff-v279.json; ready for outgoing user message, delivery not recorded in advance. Spare may be pre-uploaded; Monday portal submission reserved for18:00 final choice.',
    'S3 selected jobs:5/5 raw identity GO but full parity NO-GO;P50 580/634,P30 unexpected58,notebook316/317,5 timeout50/60 slowT4; no final build/seal/C4.',
    'Selected S3 diagnosis: all54 P50 differences=1 hard timeout+53 unavailable-model fallbacks after lifetime3 restarts;58 P30=53 failed-baseline comparisons+5 deadline prefixes;1 notebook cutoff mismatch. No retry/source/gate/selection change follows.',
    'S3 operations BLOCKED; old import/content/final scripts have the same lossy-config assumption and need equivalent correction before any future use. Preserve both parity-evidence-v278 directories and fixed selections.',
    'VK2: F1-F3 sourcef616445c4b17ac671406813d2f2d62c985e3b3f4;2199tests/48skips/Ruff and separate source checker GO. S2 final K5/K5b PASS; strict S3-based VK2 DONE remains absent.',
    'Controller freeze:453ae9f1 retained,C2 GO. S1b portal FAIL20:55;Sunday test used,no logs available,no S1b reminders. Never hand S1/S1b as a validated output-contract fallback.',
    'BEST scored default57.65 G1d-first c360; S3 currently ineligible. Checked LB2A swap bar>=58.15,timeout50<=1/slowT4<=70; rolling image when>=+0.5 over last built leader; B scores until17:30 and may update until18:00.',
    'Public files/budget/scores and public/A152/soup candidates belong to B; Sun12/Mon20 allocation; reviewer files already handed. A hands Docker tars only.',
    'Exactly one ACTIVE15min lane-A current-chat heartbeat:lifemate-v27-m-t-phi-n-m-i-15-ph-t-2. B heartbeat untouched.',
    'Calendar section T: S3 seal04:00/hand06:00;S2 seal10:00/hand11:00;rolling leaders06:00-17:30;MODEL FREEZE18:00;prebuilt final tar18:30 else21:30,hard22:00. No rebuild after22:00; no parity/C4 means no handoff.',
    'Mon04:00 S3 seal milestone:MISSED and reported;06:00 hand remains blocked and not yet due. S2 seal/C4 complete ahead of10:00/11:00 targets.',
    'Next: deliver checked S2 fallback, monitor LB2A each heartbeat and build an eligible checked leader; final_parity_file request to B remains reserved for the final selected image.',
    'Latest heartbeat evidence:0 RUNNING/0 QUEUED;all selected/original jobs collected; S3 full NO-GO,S2 full GO/C4 GO. Raw identity alone never grants image approval.',
    'Live A-account claim/quota snapshot:' + str(snapshot_path.relative_to(repo)) + ';complete bounded owned reads at05:21,not launch admission.',
    'Idle A accounts:' + ','.join(row['account'] for row in snapshot) + ';no missing qualified job or checked new leader;reserve for checked swap/diagnosed repair,full fresh inventory/quota required before launch.',
    f'Disk free{free:.2f}GiB;floor80 and95 before build/export/import;preserve S1/S1b/S2 sealed archives and protected images.',
    'Storage cleanup/ASR clones completed and checked; retired02:06 clone and failed hardlink plans are not replayable. Never modify model bytes through shared hardlinks.',
    'Historical state preserved at ' + str(backup.relative_to(repo)) + '; current README supersedes old active commands and pending lines.',
]
now_path.write_text('\n'.join(lines) + '\n\n| Account' + table)
readme_path.write_text(f'''# v27.9 lane A: checked S2 spare and rolling leader

Updated {now.isoformat()}. Authority is the top v27.9 box and sections L/2/T
of research/lifemate/codex-v27-single.md, MD5 d39bdb954c184ad13b90953651b429c0.
Historical README and NOW are preserved in {backup.relative_to(repo)}.

## Current verified state

S2 final independent C4 GO05:20:31; prepared SUBMIT and ready receipt05:22:42;
separate handoff checker C/v27C-S2-handoff-v279.json GO. Exact tar:
{c4['archive']}
15755159447 bytes, MD5 {c4['md5']}.
SHA256 {c4['sha256']}.
Image {c4['image_id']}; release {c4['release_sha256']}.
F4-final alpha1+W-PL all5036e4,controller453ae9f1,recovery-only cap3;
exact-stack P50 reference55.62. P50 634/634,P30 587+47 verified prefixes,
0 unexplained,notebook317/317,0 timeout50/48 slowT4. K1-K5/K5b and both K3 PASS.
CPU3 3/3 with9 actual ToolEnv calls replayed; no RTX5090 measurement and no
separate production30s public score. All840 content matches resolved.

The outgoing message may hand the S2 spare and permit user pre-upload to Drive;
reserve Monday's portal submission for the18:00 final choice. Delivery must not
be recorded before the message. final_llm is unset and VK2 DONE remains absent
because the literal S3 final-image condition is blocked. No final-summary DONE.

S3 full parity NO-GO:580/634 P50,58 unexpected P30,316/317 notebook,
5 timeout50/60 slowT4. Separate selected diagnosis explains54/58/1 differences;
it grants no retry, selection/source/gate change or build.04:00 seal was missed;
06:00 hand remains blocked. Never reinterpret raw identity GO as full approval.

## Resume safely

Read authority,NOW,LANES,LB2A if present,owned claims and latest evidence.
Read/append English LEARN and append Vietnamese LEARN-NOTES with >> before steps.
Use .venv/bin/python and py_compile each new/changed operation under work/v27.
Refresh with live-v279-A.py; inspect its latest.json and complete log, then run
record-owned-progress-v279.py SNAPSHOT and record-ship-transition-v279.py
sequentially. Claims mutate only through the helper under its lock; a bounded
refresh is not full admission. All current selected/original jobs are collected.
Do not repeat pushes, collections or completed checkers. Current12 A accounts
are idle with no new checked LB2A leader; preserve capacity for eligible work.
Do not use checker/current-state-v279-0419.py; its absent-C4 assertions are stale.

All S2 local sessions are closed:10483,77321,79905,91728,41548,31483,15889.
91728 failed after a successful K3/load; full original failure is retained.
Exact config blobs were independently bound in archive-config-v279; the sole
diagnosed continuation checker/s2-k3-postload-v279-r02.py completed GO without
another K3/load. checker/s2-content-v279r.py and checker/s2-final-v279r.py also
completed GO. Do not rerun any of these or the tar scan/config extraction/export.
The older S3 import/content/final scripts share the faulty summary-config schema;
equivalent independently checked correction is required before future use.

## Calendar and ownership

B owns public files,Sun12/Mon20 allocation,scores,candidates and LB2A. A owns
Docker tars and A2B/A2LB/B2A/D2B. Reviewer public files are already handed.
Read LB2A each turn; candidate>=58.15,own scored timeout50<=1/T4slow<=70,
checked binding and export required for rolling leader work. Build when the new
eligible leader improves the last built leader by>=0.5,then full P50/P30/notebook,
K1-K5/K5b and C4. One Mac build/model at a time. Final selection at18:00;
B stops scoring17:30 and may update LB2A until18:00. Never select earlier.
If the chosen image is prebuilt, recheck K3/K5 and hand18:30; otherwise build,
qualify and hand21:30,hard22:00. No rebuild after22:00. Fallback must itself have
parity/C4 GO; S2 is currently the approved spare,S3 is rejected. Final P50 public
handoff goes only through A2LB to B after the final selected image is sealed.
Use B accounts only after B records loans in LANES;none currently recorded.

Maintain exactly one active15min A heartbeat on this chat; never alter B's.
Keep80GiB throughout and95GiB before build/export/import. Preserve all sealed
archives/protected images. Completed storage cleanup and ASR clone plans are not
replayable; never modify model bytes through hardlinks. No browser,subagents,
Drive upload,portal submission,spending or merge to main.
''')
for name in ('A2B.json', 'A2LB.json'):
    path = bus / name
    document = load(path)
    assert not document.get('final_llm')
    document['S2_fallback_handoff'] = {
        'time': now.isoformat(), 'status': 'READY_FOR_OUTGOING_USER_MESSAGE',
        'archive': c4['archive'], 'md5': c4['md5'], 'bytes': c4['bytes'],
        'C4': str(c4_path.relative_to(repo)), 'C4_sha256': sha(c4_path),
        'handoff_checker': str(review_path.relative_to(repo)), 'handoff_checker_sha256': sha(review_path),
        'final_llm_selected': False, 'user_delivery_recorded': False,
        'portal_submission': False, 'Drive_upload': False,
    }
    if name == 'A2LB.json':
        document['time'] = now.isoformat()
        document['delivery']['fallback'] = 'Last sealed parity/C4 GO image; S2 is currently approved, S3 rejected.'
        document['final_parity_file']['request_when'] = 'After18:00 final model selection and final selected image C4 GO'
    path.write_text(json.dumps(document, indent=2) + '\n')
record = {'time': now.isoformat(), 'backup': str(backup.relative_to(repo)),
          'C4_sha256': sha(c4_path), 'handoff_checker_sha256': sha(review_path),
          'files': {str(path.relative_to(repo)): sha(path) for path in (now_path, readme_path, bus / 'A2B.json', bus / 'A2LB.json')},
          'final_llm_selected': False, 'B_files_written': False, 'user_delivery_recorded': False}
with (backup / 'reconciliation.json').open('x') as stream:
    json.dump(record, stream, indent=2)
    stream.write('\n')
print(json.dumps(record))
