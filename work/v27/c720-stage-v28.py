"""Refresh only the live stage and current evidence summary."""
import argparse
import json
import shutil
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
root=Path(__file__).resolve().parents[2]
bus=root/'outputs/handoff/v22'
build=root/'outputs/release/v27-g1d-c720/final-build-v279'
parser=argparse.ArgumentParser()
parser.add_argument('stage')
parser.add_argument('--session',default='none')
parser.add_argument('--next',required=True)
args=parser.parse_args()
now=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
load=lambda p:json.loads(p.read_text())
image=load(build/'image.json') if (build/'image.json').exists() else None
archive=load(build/'archive-receipt.json') if (build/'archive-receipt.json').exists() else None
c4=load(bus/'C/v27C-c720-final-v279.json') if (bus/'C/v27C-c720-final-v279.json').exists() else None
lock=root/'outputs/handoff/mac-model.lockdir/owner.json'
owner=load(lock) if lock.exists() else None
path=bus/'V27-NOW.md'
old=path.read_text()
table=old[old.index('| Account |'):]
text=f"""{now} v28 ACTIVE: {args.stage}; exec session{args.session}; single merged session.
Authority: research/lifemate/codex-v28-single.md MD5 2c5b6e8a1f5cf20bac7804c420bb052a. User resumed11:42 and approved continuing c720 with timing exception.
Exactly one15min heartbeat ACTIVE:lifemate-v27-m-t-phi-n-m-i-15-ph-t-2 targeting current chat01a1e253-5af2-7e12-ab4a-f50e079d83c6. Other schedules paused; LB2A/A2LB/V27B-NOW frozen.
Five primary jobs completed/collected/rawGO; no active claims. Three rescues skipped after11:30deadline during pause; no late launch/no new candidate jobs.
P50:632/634exact+2verified hard-timeout prefixes; P30:575exact+59verified deadline prefixes/0unexplained; notebook317/317. All61prefix states replayed.
Timing:4timeouts@50/66T4slow. Numeric gate FAIL; explicit user W1.6 acceptance CONTINUE_C720. Never say634exact. Earlier reference58.33; file18 final P50 also user-scored58.33000/checkerGO.
W2:8P30runs/2536executions (repeated panels),0hard kills/0restarts/0unavailable. Soft admission27s,cutoff28.5s. No RTX5090 timing. Runtime unchanged.
SealGO11:50: releasef7cae88c038108b4d7fc8dccb78aace882f8f90743eede9852dd9b836536f46c; sourcef616445c; controller453ae9f1 recovery+datecap3; W-PL all5036e4.
Build attempt1 canceled11:58 for disk; during shutdown free78.98GiB breached80floor. Logs retained in final-build-v279-attempt01-disk-cancel. Explicit approval removed only failed S1b/S3-staging images; independent preservationGO,42.496GiB recovered. Retry1/1 started11:59 with139.36GiB; no more blind retry.
Live image: {image['image_id'] if image else 'not yet built'}. Archive: {archive['archive'] if archive else 'not yet created'}. C4: {c4['verdict'] if c4 else 'pending'}.
Mac lock: {json.dumps(owner,ensure_ascii=False)}. Free:{shutil.disk_usage(root).free/2**30:.2f}GiB. Floors80always/95beforebuild-export-load. No additional deletion authorized.
NEXT: {args.next}
Use README-c720-v279.md with v28 override; final checker MUST be checker/c720-final-v28.py. Do not repeat weights/materialization/parity/seal or completed checkers.
File18 final-public producer/checkerGO634states/1550calls; handed12:15; user reported58.33000 at12:16. Score receipt/checkerGO12:17, exactsha1a0aa8af8ec6819fce663a5ccc0ad3e981d84a32008ed7702435ba0b71b44552. One debit17→16, Sun0/12,Mon16/20. Never replay public/score recorders.
Prepared prepare-c720-handoff-v28.py then checker/c720-handoff-v28.py afterC4GO. Hand final tar immediately with hashes; draft summary will be finalized by producer. User uploads/submits; one Docker test today final only.
Prepared freeze-c720-v28.py then --checker; never execute before18:00. Target tar16:30/latest21:30/hard22:00; portal23:59VN. No rebuild after22:00.
S2 tar remains intact/C4GO/handed05:30,MD5 374c4b8ef4fe2916f11e34e97844b8cc; public55.62. S3NO-GO; S1/S1bneverfallback.

"""
path.write_text(text+table)
print(json.dumps({'time':now,'stage':args.stage,'session':args.session,'free_gib':shutil.disk_usage(root).free/2**30}))
