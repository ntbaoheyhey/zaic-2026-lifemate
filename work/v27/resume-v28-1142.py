"""Record explicit resumption and expired preregistered rescue window."""
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
root=Path(__file__).resolve().parents[2]
now=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
p=root/'outputs/handoff/v22/V27-NOW.md'
lines=p.read_text().splitlines()
previous=lines[0]
lines[0]=now+' v28 ACTIVE: resumed by user; collect five primary c720 jobs; rescue window expired; final=c720 route.'
lines[1:1]=[
'Explicit resumption supersedes the10:13 user pause. heartbeat_gap:2026-11-16T10:13:47.816514+07:00 -> '+now+' (user-requested pause); one current-chat heartbeat ACTIVE again.',
'W1.0 rescue SKIPPED: no rescue push before11:30; user resumed11:42, so all3 preregistered attempts remain unlaunched. Preserve registry/plans/access-repair receipts; no late launch.',
'Current tools: live-v28-M.py; collect-c720-v28.py and checker/c720-qualification-v28.py (merged ownership checked by C/v27C-c720-rescue-plans-v28.json). Five original plans/inputs/source unchanged.',
]
lines=[line for line in lines if not line.startswith('Latest direct user instruction overrides older v28 STOP-only')]
p.write_text('\n'.join(lines)+'\n')
record={'time':now,'status':'SKIPPED_LAUNCH_DEADLINE','launch_deadline':'2026-11-16T11:30:00+07:00','reason':'Explicit user pause10:13 through resumption11:42; no rescue was launched. v28 requires skipping if not ready by11:30.','jobs':[r['rescue'] for r in json.loads((root/'work/v27/c720-rescue-registry-v28.json').read_text())['pairs']],'registry_unchanged':True}
q=root/'work/v27/c720-rescue-skipped-v28.json'
assert not q.exists()
q.write_text(json.dumps(record,indent=2)+'\n')
(root/'research/lifemate/v27-LEARN.md').open('a').write('\nV28 resumption '+now+': user explicitly resumed after10:13pause. W1.0 deadline11:30 passed; retain preregistration and all unlaunched rescue evidence, skip all3 rescue pushes. Continue fixed five primary qualification jobs and prepared route. No selection by results, no late launch and no source change.\n')
(root/'research/lifemate/LEARN-NOTES.md').open('a').write('- [V28 '+now[11:16]+'] KẾT QUẢ cửa sổ dự phòng: người dùng tiếp tục sau hạn11:30 → bỏ3lượt chưa launch, giữ5lượt chính và toàn bộ bằng chứng.\n')
print(json.dumps({'time':now,'rescue_status':record['status']}))
