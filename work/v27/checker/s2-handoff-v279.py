"""Independently bind the prepared S2 handoff to the unchanged approved archive."""
import hashlib
import json
import shutil
import stat
import tomllib
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[3]
bus = repo / 'outputs/handoff/v22'
build = repo / 'outputs/release/v26-s2-pre/final-build-v279'
load = lambda path: json.loads(path.read_text())
sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
started = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
ready_path = build / 'fallback-handoff-ready-v279.json'
ready = load(ready_path)
c4_path = bus / 'C/v27C-S2-final-v279.json'
c4 = load(c4_path)
assert ready['status'] == 'READY_FOR_USER_FALLBACK_HANDOFF'
assert c4['verdict'] == 'GO' and c4['stage'] == 'C4-S2' and c4['separate_checker']
assert not c4['final_llm_selected'] and not ready['final_llm_selected']
assert not load(bus / 'A2B.json').get('final_llm')
assert ready['C4'] == str(c4_path.relative_to(repo)) and ready['C4_sha256'] == sha(c4_path)
assert ready['SUBMIT'] == str((build / 'SUBMIT.md').relative_to(repo))
assert ready['SUBMIT_sha256'] == sha(build / 'SUBMIT.md')
for key in ('archive', 'bytes', 'md5', 'sha256', 'image_id', 'release_sha256'):
    assert ready[key] == c4[key], key
for key in ('K1', 'K2', 'K3_producer', 'K3_checker', 'K4', 'K5_producer',
            'K5_checker', 'K5b_producer', 'K5b_checker'):
    assert c4[key] == 'PASS', key
assert (c4['P50_identical'], c4['P30_unexplained'], c4['notebook_identical']) == (634, 0, 317)
assert (c4['P30_identical'], c4['P30_verified_deadline_prefixes']) == (587, 47)
assert (c4['public_score'], c4['timeouts_at_50s'], c4['T4_over_27_5s']) == (55.62, 0, 48)
document = (build / 'SUBMIT.md').read_text()
for field in ('md5', 'sha256', 'image_id', 'release_sha256', 'source_commit'):
    assert c4[field] in document, field
for literal in ('15,755,159,447', '18:00', '18:30', '21:30', '22:00', '55.62',
                '634/634', '317/317', 'No RTX5090', 'no separate public score',
                'Anyone with the link', 'Zalo AI Challenge2026'):
    assert literal in document, literal
assert ready['portal_submission'] is False and ready['Drive_upload'] is False
for relative, expected in c4['evidence'].items():
    assert sha(repo / relative) == expected, relative
archive = repo / ready['archive']
before = archive.lstat()
assert stat.S_ISREG(before.st_mode) and before.st_size == ready['bytes']
assert before.st_ino == ready['archive_inode'] and before.st_mtime_ns == ready['archive_mtime_ns']
md5, sha256 = hashlib.md5(), hashlib.sha256()
with archive.open('rb') as stream:
    for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b''):
        md5.update(chunk)
        sha256.update(chunk)
after = archive.lstat()
assert (before.st_ino, before.st_size, before.st_mtime_ns) == (after.st_ino, after.st_size, after.st_mtime_ns)
assert md5.hexdigest() == ready['md5'] and sha256.hexdigest() == ready['sha256']
owned = set(load(bus / 'LANES.json')['lanes']['A']['accounts'])
active_claims = [{key: item.get(key) for key in ('account', 'job', 'session', 'status')}
                 for item in load(repo / 'outputs/handoff/kaggle-claims.json')['claims']
                 if item['account'] in owned and item['status'].lower() in {'running', 'queued', 'submitted'}]
assert not active_claims, active_claims
automations = [tomllib.loads(path.read_text()) for path in Path('/Users/bao/.codex/automations').glob('*/automation.toml')]
thread_id = '01a1dfb8-d4c7-7f11-8dfb-151eb12f7e5c'
active_heartbeats = [item for item in automations if item.get('target_thread_id') == thread_id and item.get('status') == 'ACTIVE']
assert len(active_heartbeats) == 1
heartbeat = active_heartbeats[0]
assert heartbeat['id'] == 'lifemate-v27-m-t-phi-n-m-i-15-ph-t-2'
assert heartbeat['rrule'] == 'FREQ=MINUTELY;INTERVAL=15'
assert hashlib.md5((repo / 'research/lifemate/codex-v27-single.md').read_bytes()).hexdigest() == 'd39bdb954c184ad13b90953651b429c0'
free = shutil.disk_usage(repo).free / 2**30
assert free >= 80
receipt = {'started_at': started, 'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
           'verdict': 'GO', 'separate_checker': True, 'scope': 'Prepared S2 fallback handoff; not final model selection or delivery acknowledgement',
           **{key: ready[key] for key in ('archive', 'bytes', 'md5', 'sha256', 'image_id', 'release_sha256', 'C4_sha256', 'SUBMIT_sha256')},
           'ready_receipt_sha256': sha(ready_path), 'fresh_archive_hashes_rederived': True,
           'C4_evidence_files_rehashed': len(c4['evidence']), 'owned_active_claims': active_claims,
           'one_active_A_heartbeat': heartbeat['id'], 'LB2A_present': (bus / 'LB2A.json').exists(),
           'disk_free_gib': free, 'final_llm_selected': False, 'portal_submission': False,
           'Drive_upload': False, 'user_delivery_acknowledged': False}
target = bus / 'C/v27C-S2-handoff-v279.json'
with target.open('x') as stream:
    json.dump(receipt, stream, indent=2)
    stream.write('\n')
print(json.dumps({'receipt': str(target.relative_to(repo)), **receipt}))
