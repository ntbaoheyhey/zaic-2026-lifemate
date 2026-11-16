"""Record the checked missing-artifact guards without claiming an archive review."""
import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
stamp = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
scripts = ['work/v27/checker/s3-tar-scan-v279.py','work/v27/checker/s3-k3-import-v279.py']
assert not (root/'outputs/release/v27-s3/final-build-v278').exists()
assert not (root/'outputs/handoff/v22/C/v27C-S3-tar-independent-raw.json').exists()
assert not (root/'outputs/handoff/v22/C/v27C-S3-k3-import-v279.json').exists()
report = {'time':stamp,'status':'OPERATIONS_PREPARED_MISSING_ARTIFACT_GUARDS_OBSERVED',
          'scripts_sha256':{name:sha(root/name) for name in scripts},
          'observed_execute_probes':[
              {'script':scripts[0],'exit_code':2,'status':'AWAIT_EXACT_SEALED_S3_ARCHIVE','mutated':False},
              {'script':scripts[1],'exit_code':2,'status':'AWAIT_ARCHIVE_AND_RAW_SCAN','mutated':False}],
          'full_stream_scan_executed':False,'K3_executed':False,'docker_load_executed':False,
          'source_commit_changed':False,'model_loaded':False,'image_approved':False,'archive_approved':False,
          'next':'Terminal raw parity producer/checker, seal/context check, final build/K5/CPU3/export, exact archive scan/K3/import then content/static/C4.'}
target = root/'outputs/handoff/v22/C/v27C-S3-archive-operations-prepared.json'
assert not target.exists()
with target.open('x') as stream:
    json.dump(report,stream,indent=2)
    stream.write('\n')
path = root/'outputs/handoff/v22/V27-NOW.md'
lines = path.read_text().splitlines()
lines[0] = stamp+' v27.9 ACTIVE: lane A ship lane; model freeze Mon 18:00, final tar 18:30-21:30; lane B owns public'
index = next(i for i,line in enumerate(lines) if line.startswith('| Account'))
lines.insert(index,'Archive preparation22:21: independent S3 tar scan and K3/import scripts compiled; both missing-artifact --execute guards exit2 without mutation. No raw archive/C4 GO; commands in README-v279-A-next.md.')
path.write_text('\n'.join(lines)+'\n')
print(json.dumps({'time':stamp,'status':report['status'],'image_approved':False,'archive_approved':False}))
