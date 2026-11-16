"""Persist the latest explicit pause; supersedes v28's older STOP wording."""
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
root=Path(__file__).resolve().parents[2]
now=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
p=root/'outputs/handoff/v22/V27-NOW.md'
lines=p.read_text().splitlines()
lines[0]=now+' v28 PAUSED: user explicitly typed "tạm dừng" in current chat; heartbeat PAUSED; no further work until user resumes.'
lines.insert(1,'Latest direct user instruction overrides older v28 STOP-only wording. Five primary c720 Kaggle jobs left running; no rescue GPU job pushed. Rescue registry/plans GO; private-access repair execution completed, separate repair/access checker and launches NOT done. Do not repeat mutation; inspect retained receipts on resumption.')
lines.insert(2,'W2 retained S2/S3 P30 audit and separate checker GO:6runs/1902executions,0hard kills/0restarts; c720 P30 pending. SUBMIT draft at outputs/release/v27-g1d-c720/SUBMIT.md. Seal/build dry runs refused missing parity without mutation.')
p.write_text('\n'.join(lines)+'\n')
record={'time':now,'user_text':'tạm dừng','status':'PAUSED','heartbeat':'PAUSED','remote_jobs_cancelled':False,'rescue_launches':0,'next':'On explicit resumption: inspect rescue access repair receipts, separate checker, one access continuation, fresh admission/launch before11:30 if still feasible; collect primary jobs at terminal.'}
(root/'work/v27/user-pause-v28.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(record,ensure_ascii=False))
