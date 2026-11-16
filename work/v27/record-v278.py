"""Record the user's portal failure and prioritize the v27.8 output contract."""
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(root/'scripts'),str(root/'src')]
from autopilot_state import locked
from lifemate.run_io import atomic_json
bus=root/'outputs/handoff/v22'
stamp=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
with locked(bus/'B2A.json'):
    data=json.loads((bus/'B2A.json').read_text())
    old=data['s1b_portal_test']
    old.update(status='PORTAL_FAIL_OUTPUT_CONTRACT',result='FAIL invalid output: no regular /result/submission.jsonl',
        portal_result='FAIL invalid output: no regular /result/submission.jsonl',
        portal_uploaded=True,portal_time='2026-11-15T20:55:00+07:00',
        sunday_test_available=False,fix='codex-v27-single.md v27.8 §K2 F1-F3 + K5/K5b',
        root_cause='Exact portal exception unknown; private-shaped no-argument S1b reproduction pending.',
        reminder_2100_sent_before_v278_received=True,reminders_stopped=True,stdout_question_asked_at=stamp)
    data['updated_at']=stamp
    atomic_json(bus/'B2A.json',data)
with locked(bus/'V27-NOW.md'):
    lines=(bus/'V27-NOW.md').read_text().splitlines()
    lines[0]=stamp+' v27.8 ACTIVE, operations resumed; pause void; VK2 before S3 build'
    lines[1]='Authority: codex-v27-single.md v27.8 MD5 '+hashlib.md5((root/'research/lifemate/codex-v27-single.md').read_bytes()).hexdigest()+'. No helpers/browser; preserve submitted jobs.'
    lines=[line for line in lines if not line.startswith(('S1b handed','Proof1-pre all-off','S3 weights:'))]
    lines[2:2]=['S1b portal FAIL20:55: no regular /result/submission.jsonl. Sunday test used; reminders stopped. VK2 mandatory F1-F3 + K5/K5b, reproduce on unchanged S1b first; no S3 build yet.',
        'Controller FROZEN21:00:04 with C2 GO; generic rules453ae9f1 unchanged. v27.8 explicitly authorizes packaging robustness source changes after freeze.',
        'S3 prior-source P50p0 acc5 and P30p0 acc6 submitted; preserve as diagnostics. Three unsubmitted plans held for VK2 updated source. Fresh parity on corrected source required before seal.',
        'G1d c1440 public collected and independently checked NO-GO §P: identity89.27445%, empty3>2/read-only69>67. No public budget consumed.',
        'S3 weights complete/checker GO. Exact F5-final launch notebook recovered (SHA b23f5444) and G1d lineage staged r03; complete resource/dossier check remains.']
    (bus/'V27-NOW.md').write_text('\n'.join(lines)+'\n')
print(json.dumps({'time':stamp,'s1b_portal_result':'FAIL','VK2':'ACTIVE','S3_build_started':False}))
