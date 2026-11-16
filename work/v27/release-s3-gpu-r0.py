"""Close a verified terminal GPU claim while its local inference download continues."""
import hashlib
import importlib.util
import json
import sys
from datetime import datetime
from pathlib import Path

root=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(root/'scripts'),str(root/'src'),str(root/'outputs/handoff/v22/A/g1/operations-source-v1')]
from kaggle_claims import edit_claims, observe_remote_status
from v25_collect import authenticate
from lifemate.run_io import atomic_json

spec=importlib.util.spec_from_file_location('s3_collection',root/'work/v27/collect-s3-weights-r0.py')
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
qualified,result,size=module.raw_contract()
review_path=root/'outputs/handoff/v22/C/v27C-S3-weights-export-metadata.json'
review=json.loads(review_path.read_text())
assert review['verdict']=='GO' and review['release_sha256']==result['release_sha256']
job='v27b-g1d-first-merge-01'
item=module.claim()
api=authenticate(root,'acc4')
status=str(api.kernels_status(item['kernel_slug']).status).split('.')[-1]
assert status=='COMPLETE'
stamp=datetime.now().astimezone()
with edit_claims(root/'outputs/handoff/kaggle-claims.json',timeout=30,
                 handoff=str(root/'outputs/handoff/v22/V27-NOW.md')) as doc:
    current=next(c for c in doc['claims'] if c['job']==job)
    assert current['status']=='running'
    observe_remote_status(current,status,at=stamp)
    current.update(status='done',collected_at=stamp.isoformat(),
        collection_scope='Terminal raw metadata and inference manifest checked; local inference download is separate.',
        collection_checker=str(review_path.relative_to(root)),
        collection_checker_sha256=hashlib.sha256(review_path.read_bytes()).hexdigest(),
        local_weights_pending=True)
atomic_json(root/'work/v27/s3-terminal-claim-close-r0.json',{
    'time':stamp.isoformat(),'job':job,'remote_status':status,'claim_status':'done',
    'metadata_checker':str(review_path.relative_to(root)),'local_weights_pending':True,
    'reason':'Strict admission correctly rejected a terminal-but-busy claim absent from live GPU inventory; close only after exact terminal metadata GO.'})
print(json.dumps({'job':job,'status':'TERMINAL_GPU_CLAIM_CLOSED','local_weights_pending':True}))
