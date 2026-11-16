"""Apply the user's corrected18:00 model freeze and22:00 build cutoff."""
import hashlib
import json
import py_compile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
work = root/'work/v27'
bus = root/'outputs/handoff/v22'
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
stamp = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
prompt = root/'research/lifemate/codex-v27-single.md'
assert 'MODEL FREEZE Mon 16/11 18:00 VN' in prompt.read_text()
assert 'at the latest 21:30 (hard 22:00)' in prompt.read_text()
md5 = hashlib.md5(prompt.read_bytes()).hexdigest()
operations = {}
for name in ('seal-s3','build-s3-final','s3-cpu3','s3-smoke-driver','export-s3'):
    source = work/(name+'-v279.py')
    target = work/(name+'-v279m.py')
    assert not target.exists(), 'Preserve prior correction attempt'
    text = source.read_text().replace('2026-11-16T18:00:00+07:00','2026-11-16T22:00:00+07:00')
    text = text.replace('No rebuild after Monday18:00','No rebuild after Monday22:00')
    text = text.replace('work/v27/s3-cpu3-v279.py','work/v27/s3-cpu3-v279m.py')
    target.write_text(text)
    py_compile.compile(str(target),doraise=True)
    operations[target.name] = {'source':source.name,'source_sha256':sha(source),'sha256':sha(target)}
name = 's3-vm-v279.py'
operations[name] = {'source':'s1b-vm.py','source_sha256':sha(work/'s1b-vm.py'),'sha256':sha(work/name)}
prepared = {'time':stamp,'status':'PREPARED_SYNTAX_CHECKED_NOT_EXECUTED',
            'operations':operations,'inference_source_changed':False,'image_approved':False,'archive_approved':False,
            'model_freeze':'2026-11-16T18:00:00+07:00','tar_target_prebuilt':'2026-11-16T18:30:00+07:00',
            'tar_target_new_build':'2026-11-16T21:30:00+07:00','hard_cutoff':'2026-11-16T22:00:00+07:00'}
(work/'finishing-v279-model-freeze.json').write_text(json.dumps(prepared,indent=2)+'\n')
source = work/'checker/s3-operations-v279.py'
text = source.read_text().replace('s3-operations-v279.json','s3-operations-v279-model-freeze.json')
text = text.replace('2026-11-16T18:00:00+07:00','2026-11-16T22:00:00+07:00').replace('hard freeze guard 18:00 VN','build cutoff guard 22:00 VN')
text = text.replace("stem+'-v279.py'", "stem+'-v279m.py'")
for name in ('s3-cpu3','s3-smoke-driver','export-s3'):
    text = text.replace(name+'-v279.py',name+'-v279m.py')
checker = work/'checker/s3-operations-v279-model-freeze.py'
assert not checker.exists()
checker.write_text(text)
py_compile.compile(str(checker),doraise=True)
source = work/'readiness-v279-A.py'
text = source.read_text().replace('finishing-v279-A.json','finishing-v279-model-freeze.json')
text = text.replace('2026-11-16T18:00:00+07:00','2026-11-16T22:00:00+07:00')
target = work/'readiness-v279-model-freeze.py'
assert not target.exists()
target.write_text(text)
py_compile.compile(str(target),doraise=True)
live = work/'live-v279-A.py'
text = live.read_text()
old_label = 'v27.9 ACTIVE: lane A ship lane; choice Mon 12:00, freeze Mon 18:00; lane B owns public'
label = 'v27.9 ACTIVE: lane A ship lane; model freeze Mon 18:00, final tar 18:30-21:30; lane B owns public'
assert old_label in text
live.write_text(text.replace(old_label,label))
py_compile.compile(str(live),doraise=True)
for name in ('resume-v279-A.py','record-v279-A.py'):
    path = work/name
    text = path.read_text()
    guard = "raise SystemExit('Superseded by v27.9 model-freeze correction; use V27-NOW and README-v279-A-next.md. Historical updater disabled.')\n"
    path.write_text(guard+text)
    py_compile.compile(str(path),doraise=True)
now_path = bus/'V27-NOW.md'
lines = now_path.read_text().splitlines()
lines[0] = stamp+' '+label
for index,line in enumerate(lines):
    if line.startswith('Authority:'):
        lines[index] = 'Authority: codex-v27-single.md latest top [v27.9]/§T, MD5 '+md5+'; user follow-up distinguishes18:00 model freeze from tar delivery. Prompt bytes preserved.'
    elif line.startswith('BEST57.65'):
        lines[index] = 'BEST57.65 G1d-first c360+WPL all5036e4+recovery/date cap3; final_llm unset until Mon18:00. Checked LB2A swap bar>=58.15, timeout50<=1/slowT4<=70; rolling image when leader exceeds last built by>=0.5; B scores until17:30 and updates LB2A until18:00.'
    elif line.startswith('Public files,'):
        lines[index] = 'Public files/budget/score records and public/A152/soup candidates belong to B; Sun12/Mon20 allocation. Eight reviewer files already handed. A hands Docker tars only; revoked public hold rules stay inactive.'
    elif line.startswith('Calendar §T:'):
        lines[index] = 'Calendar §T: Sun22:30 lanes;23:30 VK2/build; Mon04:00 S3 seal/06:00 hand;10:00 S2-pre seal/11:00 hand;06:00-17:30 rolling leader builds;18:00 final_llm MODEL FREEZE;18:30 prebuilt tar or21:30 new-build tar;hard22:00 else last sealed image. No rebuild after22:00.'
    elif line.startswith('S3 final operations:'):
        lines[index] = 'S3 final operations: seal-s3-v279m.py --execute -> checker/s3-seal-v278.py -> build-s3-final-v279m.py after raw parity GO;22:00 build cutoff. K5/K5b,CPU3,K2/K3,C4 remain mandatory.'
    elif line.startswith('Finishing operations:'):
        lines[index] = 'Finishing operations: v279m copies compiled with22:00 cutoff; prior v279 preparation receipts are historical. Separate corrected-operation check pending; no seal/image/archive approval.'
    elif line.startswith('Next instructions:'):
        lines[index] = 'Next instructions: work/v27/README-v279-A-next.md and readiness-v279-model-freeze.py. A2LB uses18:00 model freeze; final_parity_file NOT_READY until final C4 GO.'
now_path.write_text('\n'.join(lines)+'\n')
path = bus/'A2LB.json'
interface = load(path)
interface['time'] = stamp
interface['candidate_request'].update(deadline='2026-11-16T18:00:00+07:00',latest='2026-11-16T18:00:00+07:00',scoring_ends='2026-11-16T17:30:00+07:00',
    required='Checked LB2A exact file/weights/controller/config binding; export_status GO preferred. A builds each leader immediately when >=0.5 above last built image; freezes final_llm at18:00.')
interface['delivery'] = {'prebuilt_by':'2026-11-16T18:30:00+07:00','new_build_by':'2026-11-16T21:30:00+07:00','hard_cutoff':'2026-11-16T22:00:00+07:00','fallback':'Last sealed, parity-checked C4 GO image; else S3.'}
interface['account_loans']['post_1800_request'] = 'At Mon18:00, B records loans of all its accounts in LANES.json for final parity; A uses each only after the owner transfer exists and fresh admission passes.'
path.write_text(json.dumps(interface,indent=2)+'\n')
path = bus/'B2A.json'
value = load(path)
progress = value['s3_v279_progress']
progress.update(time=stamp,authority='latest v27.9 top box and sectionT; user model-freeze follow-up',
    model_choice_deadline='2026-11-16T18:00:00+07:00',model_choice_latest='2026-11-16T18:00:00+07:00',
    model_freeze='2026-11-16T18:00:00+07:00',tar_target_prebuilt='2026-11-16T18:30:00+07:00',
    tar_target_new_build='2026-11-16T21:30:00+07:00',hard_freeze='2026-11-16T22:00:00+07:00',
    operations_checker='outputs/handoff/v22/C/v27C-S3-operations-v279-model-freeze.json',operations_checker_status='PENDING',
    operations_checker_sha256=None,previous_operational_receipt_superseded=True)
path.write_text(json.dumps(value,indent=2)+'\n')
receipt = {'time':stamp,'prompt_md5':md5,'prepared':prepared,'LB2A_present':(bus/'LB2A.json').exists(),
           'lane_B_files_modified':False,'source_commit_changed':False,'seal_approved':False,'image_approved':False}
(work/'apply-v279-model-freeze.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps({'time':stamp,'prompt_md5':md5,'new_operations':len(operations),'model_freeze':prepared['model_freeze'],'hard_cutoff':prepared['hard_cutoff'],'LB2A_present':receipt['LB2A_present']}))
