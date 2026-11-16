"""Resolve the one detector overlap using its exact pre-existing controller review."""
import hashlib
import json
import subprocess
from datetime import datetime
from pathlib import Path
root=Path(__file__).resolve().parents[3]
load=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
scan_path=root/'outputs/handoff/v22/C/analysis-public/v27-g1d-dossier-source-scan-r01.json'
scan=load(scan_path)
row,=scan['new_or_unreviewed_findings']
assert row['path']=='stages/v26a-g1d-pilot-03/src/lifemate/native_agent.py'
assert row['public_ids']==row['exclusive_sixgrams']==row['listening_note_exclusive_phrases']==0
assert row['listening_note_train_spec_overlap']==2
review_path=root/'outputs/handoff/v22/C/v26D-D1-independent-review.json'
review=load(review_path)
name='src/lifemate/native_agent.py'
commit='453ae9f1f3cafd4485cefbbfa2f75db458786f77'
raw=subprocess.check_output(['git','show',commit+':'+name],cwd=root)
same=hashlib.sha256(raw).hexdigest()==row['sha256']
print(json.dumps({'same_as_reviewed_controller':same,'review_status':review.get('status'),'native_source_sha256':row['sha256'],'review_sha256':sha(review_path),'review_keys':list(review)}))
if not same:
    old=root/'outputs/release/v24-solution1-c21-013/context/package'/name
    target=root/'outputs/release/v27-s3/g1d-dossier-complete-r03'/row['path']
    diff=subprocess.run(['diff','-u',str(old),str(target)],capture_output=True,text=True,check=False)
    (root/'work/v27/g1d-native-origin.diff').write_text(diff.stdout)
