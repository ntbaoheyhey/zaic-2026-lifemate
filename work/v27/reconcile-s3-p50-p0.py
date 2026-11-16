"""Complete post-push bookkeeping without repeating the existing saved push."""
import ast
import copy
import hashlib
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

root=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(root/p) for p in ('scripts','src','outputs/handoff/v22/A/g1/operations-source-v1','outputs/kaggle/group-sharing-20261105-01')]
from kaggle_claims import edit_claims, observe_remote_status
from lifemate.run_io import atomic_json
from share_records import metadata,principals
from v25_collect import authenticate
from kagglesdk.security.types.iam_service import GetIamPolicyRequest,SetIamPolicyRequest

load=lambda p:json.loads(Path(p).read_text())
now=lambda:datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
job='v27b-s3-p50-p0-01'
launch=root/'outputs/kaggle'/job/'launch'
meta=load(launch/'kernel/kernel-metadata.json')
push=load(launch/'push-result.json')
assert push['versionNumber']==1 and push['ref'].removeprefix('/code/')==meta['id']
assert not any(push.get(k) for k in ('error','invalidDatasetSources','invalidKernelSources'))
assert not (launch/'post-push-reconciled.json').exists()
api=authenticate(root,'acc5')
with api.build_kaggle_client() as client:
    detail=metadata(client,{'kind':'kernels','ref':meta['id']})
assert detail['currentVersionNumber']==1 and detail['isPrivate'] and detail['enableGpu']
assert set(detail['datasetDataSources'])==set(meta['dataset_sources'])
assert set(detail['kernelDataSources'])==set(meta['kernel_sources'])
status=str(api.kernels_status(meta['id']).status).split('.')[-1]
with edit_claims(root/'outputs/handoff/kaggle-claims.json',timeout=120,handoff=str(root/'outputs/handoff/v22/V27-NOW.md')) as doc:
    c=next(c for c in doc['claims'] if c['job']==job)
    assert c['account']=='acc5' and c['session']=='V27' and c['kernel_slug']==meta['id']
    c.update(notebook_version=1,push_binding_GO=True,status='running',
        submitted_at=load(launch/'push-attempt.json')['time'],next_status_after=(now()+timedelta(minutes=15)).isoformat())
    observe_remote_status(c,status,at=now())
helper=root/'.worktrees/ship/work/v24b/kaggle_common.py'
node=next(n for n in ast.parse(helper.read_text()).body if isinstance(n,ast.FunctionDef) and n.name=='share')
exec(compile(ast.Module(body=[node],type_ignores=[]),str(helper),'exec'))
share(api,meta['id'].split('/')[0],'kernels',meta['id'],launch/'privacy.json')
atomic_json(launch/'remote-metadata-v1.json',detail)
receipt={'time':now().isoformat(),'job':job,'status':status,'notebook_version':1,
         'binding_GO':True,'private_group_shared':True,'push_repeated':False,
         'push_result_sha256':hashlib.sha256((launch/'push-result.json').read_bytes()).hexdigest()}
atomic_json(launch/'post-push-reconciled.json',receipt)
print(json.dumps(receipt),flush=True)
