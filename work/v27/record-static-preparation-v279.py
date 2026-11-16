"""Record static-check preparation and retain the pending real-image gate."""
import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
stamp = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
script = root/'work/v27/checker/s3-static-v279.py'
assert not (root/'outputs/handoff/v22/C/v27C-S3-static-v279.json').exists()
assert not (root/'outputs/release/v27-s3/final-build-v278/image.json').exists()
record = {'time':stamp,'status':'STATIC_OPERATION_PREPARED_MISSING_SEAL_GUARD_OBSERVED',
          'script':str(script.relative_to(root)),'script_sha256':hashlib.sha256(script.read_bytes()).hexdigest(),
          'observed_execute_exit_code':2,'observed_status':'AWAIT_SEALED_S3_IMAGE','mutated_by_probe':False,
          'source_changed':False,'model_loaded':False,'static_success_exercised':False,'image_approved':False,'C4_approved':False}
target = root/'outputs/handoff/v22/C/v27C-S3-static-operation-prepared.json'
assert not target.exists()
with target.open('x') as stream:
    json.dump(record,stream,indent=2)
    stream.write('\n')
path = root/'outputs/handoff/v22/V27-NOW.md'
lines = path.read_text().splitlines()
lines[0] = stamp+' v27.9 ACTIVE: lane A ship lane; model freeze Mon 18:00, final tar 18:30-21:30; lane B owns public'
index = next(i for i,line in enumerate(lines) if line.startswith('| Account'))
lines.insert(index,'Static preparation22:34: checker/s3-static-v279.py compiled; missing sealed image --execute probe exit2 without mutation. Exact sealed-image static/parameter/content checks remain pending; no C4 approval.')
path.write_text('\n'.join(lines)+'\n')
print(json.dumps(record))
