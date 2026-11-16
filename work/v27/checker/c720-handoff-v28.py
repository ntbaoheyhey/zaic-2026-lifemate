"""Independently check the final documents against raw C4-linked receipts."""
import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[3]
build = root / 'outputs/release/v27-g1d-c720/final-build-v279'
croot = root / 'outputs/handoff/v22/C'
load = lambda p: json.loads(p.read_text())
def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
ready = load(build / 'final-handoff-ready-v28.json')
c4path = croot / 'v27C-c720-final-v279.json'
c4 = load(c4path)
assert c4['verdict']=='GO' and c4['stage']=='C4-c720' and c4['separate_checker']
assert ready['status']=='READY_FOR_USER_FINAL_C720_HANDOFF' and ready['C4_sha256']==sha(c4path)
for key in ('archive','bytes','md5','sha256','image_id','release_sha256'):
    assert ready[key]==c4[key]
for path,pin in c4['evidence'].items():
    assert sha(root/path)==pin,path
parity = load(croot/'v27C-c720-full-parity-v28.json')
assert parity['verdict']=='GO' and parity['p50_identical']==632
assert parity['timing_ship_gate_authorized'] and not parity['timing_ship_gate_pass']
assert (c4['P50_identical'],c4['P50_permitted_prefixes'],c4['P30_identical'],c4['P30_verified_deadline_prefixes'],c4['P30_unexplained'],c4['notebook_identical'])==(632,2,575,59,0,317)
assert (c4['timeouts_at_50s'],c4['T4_over_27_5s'],c4['public_score'])==(4,66,58.33)
for key in ('K1','K2','K3_producer','K3_checker','K4','K5_producer','K5_checker','K5b_producer','K5b_checker'):
    assert c4[key]=='PASS'
doc = (build/'SUBMIT.md').read_text()
summary = root/'research/lifemate/v28-final-summary.md'
assert sha(build/'SUBMIT.md')==ready['SUBMIT_sha256'] and sha(summary)==ready['summary_sha256']
assert sha(build.parent/'SUBMIT.md')==ready['root_SUBMIT_sha256']==ready['SUBMIT_sha256']
score_review=load(croot/'v27C-file18-score-v28.json')
assert score_review['verdict']=='GO' and score_review['separate_checker']
assert sha(croot/'v27C-file18-score-v28.json')==ready['final_public_score_checker_sha256']
assert ready['final_public_score']==score_review['public_score']==58.33
assert ready['final_public_sha256']==score_review['sha256']
assert score_review['sha256'] in doc and 'public58.33000' in doc
for key in ('md5','sha256','image_id','release_sha256','source_commit','public_reference_sha256'):
    assert c4[key] in doc,key
for literal in ('632/634','317/317','4 timeouts@50','66 T4','Numeric timing gate FAILED','No RTX5090','Anyone with the link','Zalo AI Challenge2026','not yet reported','2536 sample executions'):
    assert literal in doc,literal
assert 'PENDING' not in summary.read_text()
assert 'Monday16/20 remaining' in summary.read_text()
assert '| 18 | final-image c720 P50 parity |' in summary.read_text()
archive = root/ready['archive']
before=archive.stat()
assert archive.is_file() and not archive.is_symlink()
assert (before.st_size,before.st_ino,before.st_mtime_ns)==(ready['bytes'],ready['archive_inode'],ready['archive_mtime_ns'])
digests={'md5':hashlib.md5(),'sha256':hashlib.sha256()}
with archive.open('rb') as f:
    for block in iter(lambda:f.read(8*1024*1024),b''):
        for d in digests.values():d.update(block)
assert all(d.hexdigest()==ready[k] for k,d in digests.items())
after=archive.stat()
assert (before.st_size,before.st_ino,before.st_mtime_ns)==(after.st_size,after.st_ino,after.st_mtime_ns)
assert not ready['portal_submission'] and not ready['Drive_upload']
assert shutil.disk_usage(root).free/2**30>=80
receipt={'time':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),'verdict':'GO','separate_checker':True,
         'scope':'Exact c720 final archive and user handoff documents; no upload or portal-result claim.',
         **{k:ready[k] for k in ('archive','bytes','md5','sha256','image_id','release_sha256','C4_sha256','SUBMIT_sha256','summary_sha256')},
         'archive_hashes_recomputed':True,'P50_identical':632,'P50_permitted_prefixes':2,
         'timing_numeric_gate_pass':False,'timing_exception_user_approved':True,
         'portal_submission':False,'Drive_upload':False}
with (croot/'v27C-c720-handoff-v28.json').open('x') as f:
    json.dump(receipt,f,indent=2)
    f.write('\n')
print(json.dumps(receipt))
