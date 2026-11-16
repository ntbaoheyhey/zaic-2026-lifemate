import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
root=Path(__file__).resolve().parents[2]
now=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
p=root/'outputs/handoff/v22/V27-NOW.md'
old=p.read_text()
backup=root/'work/v27/state-before-v28-seal.md'
assert not backup.exists()
backup.write_text(old)
table=old[old.index('| Account |'):]
header=[
now+' v28 ACTIVE: C720_V28_PARITY_GO_USER_TIMING_ACCEPTED; seal/check/build next; single merged session.',
'Authority: research/lifemate/codex-v28-single.md MD5 2c5b6e8a1f5cf20bac7804c420bb052a. User explicitly resumed11:42 and selected continue c720 after timing choice11:46.',
'Exactly one current-chat15min heartbeat ACTIVE:lifemate-v27-m-t-phi-n-m-i-15-ph-t-2; all other LifeMate schedules PAUSED. LB2A/A2LB/V27B-NOW frozen history.',
'Five primary c720 jobs COMPLETE, collected and independently rawGO. Claims closed through kaggle_claims. Three rescues SKIPPED after11:30launch deadline during user pause10:13–11:42; registry immutable.',
'V28 parity producer/checkerGO: P50 632/634 exact+2verified hard-timeout prefixes; P30 575exact+59verified deadline prefixes/0unexplained; notebook317/317. All61prefix states reexecuted.',
'Timing4timeout50/66T4slow: numeric gate FAIL, explicit user choice CONTINUE_C720 authorizes W1.6 exception. work/v27/c720-timing-decision-v28.json. Never describe632as634exact.',
'W2: six old P30runs1902executions+two c720P30runs634executions all0hard kills/0worker restarts. Actual soft deadline27s; 28.5swork cutoff. Source unchangedf616445c; controller453ae9f1 recovery+datecap3.',
'Use v28 host adapters: seal-c720-v28.py; checker/c720-seal-v28.py; checker/c720-final-v28.py. Other checked build/K5/static/CPU3/export/K3/content steps remain in README-c720-v279.md. Do not run old seal/full-parity/final checker.',
'Next: seal once, separate seal checker; build-c720-v279.py --execute; K1→K5/K5b producer+checker→static→CPU3driver+checker→one export→K3twice→C4→immediate handoff.',
'No c720 image/archive/C4 approval yet. Local weights/context alreadyGO; never redownload/re-materialize. Host adapters4/8negative cases+5contract testsGO;2199source tests/Ruff proof remains exact.',
'S2 fallback alreadyC4GO/handed05:30; preserve archive MD5 374c4b8ef4fe2916f11e34e97844b8cc;15,755,159,447bytes. S3NO-GO; S1/S1bneverfallback.',
'Public budget Sun0/12,Mon17/20; c720 scored reference58.33 SHA256599446b34353a7a5a9941e9ddd232b9e497baad6d548b01a33637f4c50c6718a. No new candidate jobs. Final P50differs2rows; eligible for one checked public handoff after final-image binding.',
'Target tar16:30; model freeze18:00; latest21:30/hard22:00; portal23:59VN. User performs Drive upload and portal submission; today one Docker test final only.',
'Disk latest117.39GiB; floors80always/95beforebuild-export-load. No deletion authorized. No Mac model/build active before seal.',
'Draft SUBMIT at outputs/release/v27-g1d-c720/SUBMIT.md; draft summary research/lifemate/v28-final-summary.md. Fill exact archive fields only afterC4.',
]
p.write_text('\n'.join(header)+'\n\n'+table)
r=root/'work/v27/README-c720-v279.md'
r.write_text('V28 OVERRIDE '+now+': all5primary jobs collected/rawGO; v28 parityGO632exact+2prefixes/P30zero unexplained/notebook317. Explicit user timing acceptance4/66. Use seal-c720-v28.py, checker/c720-seal-v28.py and checker/c720-final-v28.py; v28 full parity receipt. Other build/finish commands below unchanged. Rescue skipped11:30; buses frozen; only M session/oneheartbeat. Never run old seal or old final checker.\\n\\n'.replace('\\n','\n')+r.read_text())
(root/'research/lifemate/LEARN-NOTES.md').open('a').write('- [V28 '+now[11:16]+'] KẾT QUẢ parity/chuẩn bị seal: checkerGO632đúng+2prefix,61state replay;5test và8ca từ chối đạt; người dùng chấp thuận timing4/66, giữ nguồn f616445c.\n')
print('Saved exact v28 stage and operation overrides.')
