"""Launch the byte-identical corrected pair after its queued predecessor is retired."""
import datetime
import json
from pathlib import Path
from kaggle_common import BUS, atomic_json, authenticate, launch, load, locked, metadata, now, sha

root = Path('outputs/release/v24-solution1-c21-013')
retry = load(root/'paired-p1-attempt3-preparation.json')
old, new = retry['retry_of'], retry['job']
assert old == 'v24b-s1-c21-013-paired-p1-02' and new == 'v24b-s1-c21-013-paired-p1-03'
assert retry['attempt'] == 3 and retry['same_frozen_payload']
assert now() >= datetime.datetime.fromisoformat('2026-11-15T00:30:00+07:00')
assert now() < datetime.datetime.fromisoformat('2026-11-16T18:00:00+07:00')
job = Path('kaggle/jobs')/new
pre = load(job/'cpu-preflight.json')
old_pre = load(Path('kaggle/jobs')/old/'cpu-preflight.json')
assert sha(job/'kernel/notebook.ipynb') == pre['notebook_sha256'] == retry['notebook_sha256']
assert sha(root/'source-correction.json') == retry['source_correction_sha256']
assert sha(root/'qualification-context/release.json') == pre['plan']['qualified_release_sha256']
assert {k:v for k,v in pre['plan'].items() if k != 'job'} == {k:v for k,v in old_pre['plan'].items() if k != 'job'}
assert (job/'kernel/notebook.ipynb').read_bytes().replace(new.encode(),old.encode()) == (Path('kaggle/jobs')/old/'kernel/notebook.ipynb').read_bytes()
assert pre['datasets'] == old_pre['datasets'] and pre['kernels'] == old_pre['kernels']
old_claim = next(c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job']==old)
assert old_claim['session']=='V24B' and old_claim['status']=='done'
terminal=load(Path('outputs/kaggle')/old/'collected/terminal.json')
assert terminal['remote_status'] in {'CANCELLED','CANCEL_ACKNOWLEDGED'}
assert old_claim['collected_at'] and terminal['job']==old
old_api,_=authenticate(old_claim['account'])
assert str(old_api.kernels_status(old_claim['kernel_slug']).status).split('.')[-1] in {'CANCELLED','CANCEL_ACKNOWLEDGED'}
assert not (Path('outputs/kaggle')/new/'launch/push-attempt.json').exists()
prereg=load(Path('kaggle/jobs')/old/'preregistration.json')
prereg.update(time=now().isoformat(),job=new,attempt=3,retry_of=old,retry_reason='Original remained QUEUED through the registered00:30 review; terminal retirement verified; identical payload moves to the explicitly released idle loan.')
atomic_json(job/'preregistration.json',prereg)
with locked(BUS/'B-NOW.md'):
 p=BUS/'B-NOW.md';lines=p.read_text().splitlines();lines[3]='Current action: launch pairedp1 attempt3 on explicitly loaned acc1 after exact queued predecessor terminal;fresh live admission.';lines[-1]='Updated: '+now().isoformat();p.write_text('\n'.join(lines)+'\n')
api,owner=authenticate('acc1')
with api.build_kaggle_client() as client:
 for kind,refs in [('datasets',pre['datasets']),('kernels',pre['kernels'])]:
  for ref in refs:assert metadata(client,{'kind':kind,'ref':ref})['isPrivate']
launch('acc1',new,api,owner,gpu=True,kernels=pre['kernels'],datasets=pre['datasets'],seconds=14400,attempt=3,note='Queued predecessor terminal and collected; unchanged C21-013 corrected S1 full317 P50/P30 pair; same samples/weights/source; physical cap8h.')
record={'time':now().isoformat(),'status':'SUBMITTED_PRIVATE_GROUP_SHARED','job':new,'retry_of':old,'account':'acc1','attempt':3,'source_commit':pre['source_commit'],'prepared_notebook_sha256':retry['notebook_sha256'],'source_and_weights_unchanged':True,'same_samples_and_gates':True,'terminal_receipt':str(Path('outputs/kaggle')/old/'collected/terminal.json')}
atomic_json(root/'paired-p1-attempt3-launch.json',record)
print(json.dumps(record),flush=True)
