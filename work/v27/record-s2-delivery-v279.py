"""Record the prior visible S2 chat handoff without claiming an upload or selection."""
import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[2]
bus = repo / 'outputs/handoff/v22'
build = repo / 'outputs/release/v26-s2-pre/final-build-v279'
load = lambda path: json.loads(path.read_text())
sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
now = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
ready_path = build / 'fallback-handoff-ready-v279.json'
ready = load(ready_path)
c4_path = bus / 'C/v27C-S2-final-v279.json'
check_path = bus / 'C/v27C-S2-handoff-v279.json'
c4, check = load(c4_path), load(check_path)
assert c4['verdict'] == check['verdict'] == 'GO'
assert c4['separate_checker'] and check['separate_checker']
assert check['C4_sha256'] == sha(c4_path) == ready['C4_sha256']
assert check['ready_receipt_sha256'] == sha(ready_path)
assert check['SUBMIT_sha256'] == sha(build / 'SUBMIT.md') == ready['SUBMIT_sha256']
assert not load(bus / 'A2B.json').get('final_llm')
archive = repo / ready['archive']
metadata = archive.stat()
assert metadata.st_size == ready['bytes'] and metadata.st_ino == ready['archive_inode']
assert metadata.st_mtime_ns == ready['archive_mtime_ns']
receipt = {
    'recorded_at': now, 'status': 'FALLBACK_TAR_LINK_HANDED_IN_CHAT',
    'scope': 'S2 spare only; not final model selection or user upload confirmation',
    'chat': '01a1dfb8-d4c7-7f11-8dfb-151eb12f7e5c',
    'observed_message': 'Immediately preceding assistant final answer before the05:30 heartbeat; contains the absolute tar link, bytes, MD5, C4/K3/parity, stack/score limitations and portal reservation.',
    'message_after': '2026-11-16T05:29:30+07:00',
    'message_before': '2026-11-16T05:30:38.943+07:00',
    'exact_message_timestamp_not_measured': True,
    **{key: ready[key] for key in ('archive', 'bytes', 'md5', 'sha256', 'image_id', 'release_sha256')},
    'C4': str(c4_path.relative_to(repo)), 'C4_sha256': sha(c4_path),
    'handoff_checker': str(check_path.relative_to(repo)), 'handoff_checker_sha256': sha(check_path),
    'SUBMIT_sha256': sha(build / 'SUBMIT.md'), 'user_delivery_recorded': True,
    'user_download_confirmed': False, 'Drive_upload_confirmed': False,
    'portal_submission_confirmed': False, 'final_llm_selected': False,
}
target = build / 'fallback-chat-handoff-v279.json'
with target.open('x') as stream:
    json.dump(receipt, stream, indent=2)
    stream.write('\n')
for name in ('A2B.json', 'A2LB.json'):
    path = bus / name
    document = load(path)
    assert not document.get('final_llm')
    document['S2_fallback_handoff'] = {
        **receipt, 'receipt': str(target.relative_to(repo)), 'receipt_sha256': sha(target),
    }
    if name == 'A2LB.json':
        document['time'] = now
    path.write_text(json.dumps(document, indent=2) + '\n')
path = bus / 'V27-NOW.md'
lines = path.read_text().splitlines()
lines[0] = now + ' v27.9 ACTIVE: lane A ship lane; model freeze Mon 18:00, final tar 18:30-21:30; lane B owns public'
for index, line in enumerate(lines):
    if line.startswith('S2 handoff:'):
        lines[index] = 'S2 handoff: tar link handed in the prior chat final message between05:29:30 and05:30:38; receipt final-build-v279/fallback-chat-handoff-v279.json. No confirmed download/upload/portal submission. Spare only;18:00 final choice unchanged.'
    elif line.startswith('Next:'):
        lines[index] = 'Next: monitor LB2A each heartbeat and build an eligible checked leader;S2 fallback already handed,do not repeat delivery. Final P50 public request belongs to B after the18:00 final selection/seal.'
path.write_text('\n'.join(lines) + '\n')
readme = repo / 'work/v27/README-v279-A-next.md'
old = '''The outgoing message may hand the S2 spare and permit user pre-upload to Drive;
reserve Monday's portal submission for the18:00 final choice. Delivery must not
be recorded before the message. final_llm is unset and VK2 DONE remains absent
because the literal S3 final-image condition is blocked. No final-summary DONE.'''
new = '''The S2 spare tar link was handed in the preceding chat final message between
05:29:30 and05:30:38; fallback-chat-handoff-v279.json records this observed event.
No download,Drive upload or portal submission has been confirmed. Do not hand
the spare again. Monday's portal choice remains18:00. final_llm is unset and
VK2 DONE remains absent because the literal S3 final-image condition is blocked.
No final-summary DONE. The ready receipt remains preserved as preparation history.'''
text = readme.read_text()
assert old in text
readme.write_text(text.replace(old, new))
print(json.dumps({'receipt': str(target.relative_to(repo)), 'sha256': sha(target), 'status': receipt['status']}))
