"""Prepare/check the final image's exact raw P50 public file without resubmission."""
import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
root=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(root/'.worktrees/ship/scripts'),str(root/'.worktrees/ship/src')]
from lifemate.data import load_runtime
from v24_release_parity import read_rows,same_prediction
load=lambda p:json.loads(p.read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
parser=argparse.ArgumentParser();parser.add_argument('--checker',action='store_true');args=parser.parse_args()
base=root/'outputs/release/v27-g1d-c720'
croot=root/'outputs/handoff/v22/C'
required=[base/'final-build-v279/image.json',croot/'v27C-c720-static-v279.json']
assert all(p.exists() for p in required),'Final image/static approval required before public preparation'
image,static=[load(p) for p in required]
assert static['verdict']=='GO' and static['separate_checker']
assert static['image_id']==image['image_id']
assert static['release_sha256']==image['release_sha256']==sha(base/'context-v279/release.json')
release=load(base/'context-v279/release.json')
parity_review=load(croot/'v27C-c720-full-parity-v28.json')
assert parity_review['verdict']=='GO' and parity_review['separate_checker']
assert parity_review['timing_ship_gate_authorized']
assert release['source_commit']=='f616445c4b17ac671406813d2f2d62c985e3b3f4'
reference=root/'outputs/public/v27.9-mon/15-g1d-c720.jsonl'
assert sha(reference)==release['reference_public_sha256']
raw=[]
pins={}
for shard in [0,1]:
    out=root/f'outputs/kaggle/v27b-c720-p50-p{shard}-01/collected'
    check=load(croot/f'v27C-v27b-c720-p50-p{shard}-01.json')
    assert check['verdict']=='GO' and check['separate_checker']
    assert check['collection_sha256']==sha(out/'collection.json')
    assert check['prediction_sha256']==sha(out/'submission.jsonl')
    raw.extend(read_rows(out/'submission.jsonl',timed=True))
    pins[str((out/'submission.jsonl').relative_to(root))]=sha(out/'submission.jsonl')
rows=[{k:r[k] for k in ['id','tool_calls','state_hash']} for r in raw]
refs=read_rows(reference,timed=False)
assert len(rows)==634
assert sum(same_prediction(a,b) for a,b in zip(refs,rows,strict=True))==632
target=root/'outputs/public/v28-final/18-c720-final-parity.jsonl'
receipt=root/('outputs/handoff/v22/C/v27C-c720-final-public-v28.json' if args.checker else 'work/v27/final-public-c720-v28.json')
assert not receipt.exists()
if args.checker:
    assert read_rows(target,timed=False)==rows
else:
    assert not target.exists()
    target.parent.mkdir(exist_ok=True)
    target.write_text(''.join(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n' for r in rows))
kit=Path.home()/'Downloads/train+public_test'
runtime=load_runtime(kit,'public_test')
calls=0
for row in rows:
    env=runtime.ToolEnv('public_test',row['id'],root=kit)
    for call in row['tool_calls']:
        env.call(call['name'],call['arguments'])
        calls+=1
    assert env.get_tool_calls()==row['tool_calls']
    assert env.get_state_hash()==row['state_hash']
label='checker' if args.checker else 'producer'
result=subprocess.run([sys.executable,'-m','zaic_tools','--split','public_test','--root',str(kit),'--validate',str(target)],
    cwd=kit/'public_test',capture_output=True,text=True,check=False,timeout=120)
log=root/f'work/v27/final-public-c720-v28-{label}-kit.log'
assert not log.exists()
log.write_text(result.stdout+result.stderr)
assert result.returncode==0
report={'time':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),'verdict':'GO' if args.checker else 'PRODUCED',
    'file':str(target.relative_to(root)),'sha256':sha(target),'samples':634,'actual_calls_reexecuted':calls,
    'all_state_hashes_reexecuted':True,'reference_identical':632,'permitted_prefix_differences':2,
    'image_id':image['image_id'],'sealed_release_sha256':sha(base/'context-v279/release.json'),
    'source_commit':release['source_commit'],'controller_commit':'453ae9f1f3cafd4485cefbbfa2f75db458786f77',
    'public_score':None,'earlier_same_stack_reference_score':58.33,'timeouts_at_50s':4,'T4_over_27_5s':66,
    'separate_checker':args.checker,'producer_metrics_read':False,
    'raw_sha256':pins,'kit_log_sha256':sha(log),'static_checker_sha256':sha(croot/'v27C-c720-static-v279.json'),
    'parity_checker_sha256':sha(croot/'v27C-c720-full-parity-v28.json'),'budget_debit':0,'submitted':False}
receipt.write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k] for k in ['verdict','file','sha256','samples','actual_calls_reexecuted','separate_checker']}))
