"""Prepare merged live refresh and immutable rescue notebooks from checked originals."""
import ast
import copy
import hashlib
import json
import py_compile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
root = Path(__file__).resolve().parents[2]
now = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
load = lambda p: json.loads(p.read_text())
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
learn = root/'research/lifemate/v27-LEARN.md'
with learn.open('a') as f:
    f.write(f'\nV28 timestamp correction {now}: preceding manually labeled10:10/10:12 notes were written before initialization at10:09:13; those labels were estimates, not event timestamps. Filesystem execution and registry timestamps are authoritative. The repeated compile diagnostics were local pre-execution syntax checks; initialization executed only once.\n')
    f.write(f'\n## V28 W1 rescue preparation and merged operations — {now}\nRead proven c720 launch/access/checker/collector code and S3 rescue notebook decoder. Old ownership checks select LANES.A and must select merged LANES.M under v28. Preserve original qualified source/release and first-attempt receipts. Derive a separate rescue preparation with literal job-id substitution only; independently decode and compare source/inputs/plans before launch. Use exact original source directory and private input versions, fresh exhaustive admission and6 physical GPU h+1 reserve. No change to shipped runtime.\n')
with (root/'research/lifemate/LEARN-NOTES.md').open('a') as f:
    f.write(f'- [V28 {now[11:16]}] Chuẩn bị dự phòng: mã c720/S3 đã có kiểm tra → chỉ đổi job-id, giữ nguồn/input; sửa quyền M và kiểm tra độc lập trước launch. Nhãn giờ10:10/10:12 trước đó là ước lượng; thời điểm thật theo registry10:09.\n')
p = root/'work/v27/live-v279-A.py'
s = p.read_text().replace("['lanes']['A']", "['lanes']['M']").replace('live-v279-A', 'live-v28-M')
s = s.replace('v27.9 ACTIVE: lane A ship lane; model freeze Mon 18:00, final tar 18:30-21:30; lane B owns public', 'v28 ACTIVE: single merged session (lanes A+B); final = c720 route; pause void')
s = s.replace('Live A-account', 'Live M-account').replace('Idle A accounts:', 'Idle M accounts:')
s = s.replace('Reserve for checked rolling-leader work; current five qualification jobs already assigned; no duplicate work', 'Reserve for preregistered c720 rescue only; no new candidate jobs')
s = s.replace('Live M-account\', \'Idle M accounts:', 'Live A-account\', \'Idle A accounts:\', \'Live M-account\', \'Idle M accounts:')
q = root/'work/v27/live-v28-M.py'
q.write_text(s)
py_compile.compile(str(q), doraise=True)
original = root/'outputs/release/v27-g1d-c720/qualification-v279'
dest = root/'outputs/release/v27-g1d-c720/qualification-rescue-v28'
assert not dest.exists()
dest.mkdir()
registry = root/'work/v27/c720-rescue-registry-v28.json'
selection = copy.deepcopy(load(original/'receipt.json'))
selection['jobs'] = []
for pair, account in zip(load(registry)['pairs'], ['acc21','acc18','acc16'], strict=True):
    old, job = pair['primary'], pair['rescue']
    old_plan = load(original/(old+'.plan.json'))
    old_nb = load(original/(old+'.ipynb'))
    nb = copy.deepcopy(old_nb)
    code = ''.join(old_nb['cells'][0]['source'])
    plan = {**old_plan, 'job': job}
    assert code.count(repr(old_plan)) == 1
    nb['cells'][0]['source'] = code.replace(repr(old_plan), repr(plan), 1).splitlines(keepends=True)
    ast.parse(''.join(nb['cells'][0]['source']))
    (dest/(job+'.plan.json')).write_text(json.dumps(plan, indent=2)+'\n')
    (dest/(job+'.ipynb')).write_text(json.dumps(nb, indent=2)+'\n')
    item = next(x for x in load(original/'receipt.json')['jobs'] if x['job']==old)
    selection['jobs'].append({**item,'job':job,'account':account,'replaces':old,
        'plan_sha256':sha(dest/(job+'.plan.json')), 'notebook_sha256':sha(dest/(job+'.ipynb'))})
selection.update(time=now, finish_by='2026-11-16T14:30:00+07:00', status='RESCUE_PREPARED_REQUIRE_CHECKER_ACCESS_ADMISSION',
    original_preparation_sha256=sha(original/'receipt.json'),registry_sha256=sha(registry),GPU_started=False)
(dest/'receipt.json').write_text(json.dumps(selection,indent=2)+'\n')
print(json.dumps({'prepared_at':now,'rescue_jobs':[{'job':r['job'],'account':r['account']} for r in selection['jobs']]}))
