"""Verify and record the corrected active schedule, interfaces and script deadlines."""
import hashlib
import json
import tomllib
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[3]
bus = root/'outputs/handoff/v22'
work = root/'work/v27'
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
stamp = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
prompt = root/'research/lifemate/codex-v27-single.md'
md5 = hashlib.md5(prompt.read_bytes()).hexdigest()
checker = bus/'C/v27C-S3-operations-v279-model-freeze.json'
review = load(checker)
assert review['verdict'] == 'GO' and review['separate_checker']
assert not review['image_approved'] and review['negative_test']['mutated'] is False
interface = load(bus/'A2LB.json')
assert interface['candidate_request']['deadline'] == interface['candidate_request']['latest'] == '2026-11-16T18:00:00+07:00'
assert interface['candidate_request']['scoring_ends'] == '2026-11-16T17:30:00+07:00'
assert interface['delivery'] == {
    'prebuilt_by':'2026-11-16T18:30:00+07:00','new_build_by':'2026-11-16T21:30:00+07:00',
    'hard_cutoff':'2026-11-16T22:00:00+07:00','fallback':'Last sealed, parity-checked C4 GO image; else S3.'}
schedule = tomllib.loads((Path.home()/'.codex/automations/lifemate-v27-m-t-phi-n-m-i-15-ph-t-2/automation.toml').read_text())
assert schedule['status'] == 'ACTIVE' and schedule['rrule'] == 'FREQ=MINUTELY;INTERVAL=15'
assert schedule['target_thread_id'] == '01a1dfb8-d4c7-7f11-8dfb-151eb12f7e5c'
assert '18:00 VN is the MODEL freeze' in schedule['prompt'] and 'No rebuild after 22:00' in schedule['prompt']
assert not any(t in schedule['prompt'] for t in ('12:00','12:30'))
active = [tomllib.loads(p.read_text()) for p in (Path.home()/'.codex/automations').glob('lifemate*/automation.toml')]
ours = [s['id'] for s in active if s.get('status') == 'ACTIVE' and s.get('target_thread_id') == schedule['target_thread_id']]
assert ours == [schedule['id']]
prepared = load(work/'finishing-v279-model-freeze.json')
for name,record in prepared['operations'].items():
    assert sha(work/name) == record['sha256']
for name in ('seal-s3-v279m.py','build-s3-final-v279m.py','s3-cpu3-v279m.py','export-s3-v279m.py'):
    text = (work/name).read_text()
    assert '2026-11-16T22:00:00+07:00' in text and '2026-11-16T18:00:00+07:00' not in text
for name in ('resume-v279-A.py','record-v279-A.py'):
    assert (work/name).read_text().startswith('raise SystemExit(')
for path in (bus/'V27-NOW.md',work/'README-v279-A-next.md',work/'live-v279-A.py'):
    assert not any(t in path.read_text() for t in ('12:00','12:30')), str(path)
now_path = bus/'V27-NOW.md'
lines = now_path.read_text().splitlines()
assert md5 in now_path.read_text()
lines[0] = stamp+' v27.9 ACTIVE: lane A ship lane; model freeze Mon 18:00, final tar 18:30-21:30; lane B owns public'
for i,line in enumerate(lines):
    if line.startswith('Finishing operations:'):
        lines[i] = 'Finishing operations: v279m copies compiled with22:00 cutoff; corrected separate preparation checker GO and no-mutation parity guard PASS. Earlier preparation receipts are historical; final seal/image/archive remain unapproved.'
now_path.write_text('\n'.join(lines)+'\n')
path = bus/'B2A.json'
data = load(path)
progress = data['s3_v279_progress']
assert progress['model_freeze'] == '2026-11-16T18:00:00+07:00'
progress.pop('hard_freeze',None)
progress.update(time=stamp,operations_checker_status='GO',operations_checker_sha256=sha(checker),
                hard_tar_deadline='2026-11-16T22:00:00+07:00',build_cutoff='2026-11-16T22:00:00+07:00')
path.write_text(json.dumps(data,indent=2)+'\n')
receipt = {'time':stamp,'verdict':'GO','scope':'Corrected active model-freeze/tar timeline and operational preparation only.',
           'prompt_md5':md5,'model_freeze':progress['model_freeze'],
           'tar_target_prebuilt':progress['tar_target_prebuilt'],'tar_target_new_build':progress['tar_target_new_build'],
           'hard_tar_deadline':progress['hard_tar_deadline'],'one_active_current_chat_heartbeat':True,
           'operations_checker':str(checker.relative_to(root)),'operations_checker_sha256':sha(checker),
           'LB2A_present':(bus/'LB2A.json').exists(),'lane_B_ownership_preserved':True,
           'source_commit_changed':False,'image_approved':False,'archive_approved':False}
target = bus/'C/v27C-v279-model-freeze-followup.json'
assert not target.exists()
with target.open('x') as stream:
    json.dump(receipt,stream,indent=2)
    stream.write('\n')
print(json.dumps(receipt))
