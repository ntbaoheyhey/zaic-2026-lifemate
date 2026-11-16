"""Record the explicit in-chat approval of the two-image deletion plan."""
import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
folder=Path(__file__).resolve().parents[2]/'work/v27/c720-image-space-v28'
plan=json.loads((folder/'plan.json').read_text())
approval={'time':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
          'source':'Explicit user answer in current chat',
          'explicit_user_answer':'Cho phép xóa đúng2 image (khuyến nghị)',
          'approved_targets':plan['targets'],'reclaim_already_free_blocks':True,
          'plan_sha256':hashlib.sha256((folder/'plan.json').read_bytes()).hexdigest(),
          'scope':'Exactly failed S1b and S3-staging images; preserve every other image, tar, source, weights and receipts. No prune.'}
with (folder/'approval.json').open('x') as f:
    json.dump(approval,f,indent=2)
    f.write('\n')
print(json.dumps({'status':'EXPLICIT_APPROVAL_RECORDED','targets':approval['approved_targets']}))
