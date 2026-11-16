"""Separate structural checker of immutable rescue notebook and operations changes."""
import ast
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
root=Path(__file__).resolve().parents[3]
load=lambda p:json.loads(p.read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
work=root/'work/v27'
bus=root/'outputs/handoff/v22'
original=root/'outputs/release/v27-g1d-c720/qualification-v279'
rescue=original.parent/'qualification-rescue-v28'
registry=work/'c720-rescue-registry-v28.json'
reg=load(registry)
receipt=load(rescue/'receipt.json')
prior=load(bus/'C/v27C-c720-parity-plans-v279.json')
assert prior['verdict']=='GO' and prior['separate_checker']
assert receipt['original_preparation_sha256']==prior['preparation_receipt_sha256']==sha(original/'receipt.json')
assert receipt['registry_sha256']==sha(registry)
assert reg['registered_before_new_c720_results_seen']
assert reg['max_attempts_per_rescue']==1 and not reg['p30_rescues']
assert datetime.fromisoformat(reg['registered_at'])<datetime.fromisoformat(receipt['time'])
assert 'V28 R0 merged-session transition' in (root/'research/lifemate/v27-LEARN.md').read_text()
assert reg['source_commit']==receipt['source_commit']==prior['source_commit']
assert len(receipt['jobs'])==3
checked=[]
for item,pair in zip(receipt['jobs'],reg['pairs'],strict=True):
    old,job=pair['primary'],pair['rescue']
    assert item['job']==job and item['replaces']==old
    assert item['account'] in load(bus/'LANES.json')['lanes']['M']['accounts']
    first=load(original/(old+'.plan.json'))
    plan=load(rescue/(job+'.plan.json'))
    assert plan=={**first,'job':job}
    before=load(original/(old+'.ipynb'))
    after=load(rescue/(job+'.ipynb'))
    code=''.join(after['cells'][0]['source'])
    ast.parse(code)
    assert code.replace(repr(plan),repr(first),1)==''.join(before['cells'][0]['source'])
    after['cells'][0]['source']=before['cells'][0]['source']
    assert after==before
    assert plan['hard_wall_seconds']==10800 and plan['physical_gpu_hour_cap']==6
    for key,suffix in [('plan_sha256','.plan.json'),('notebook_sha256','.ipynb')]:
        assert item[key]==sha(rescue/(job+suffix))
    checked.append({k:item[k] for k in ('job','plan_sha256','notebook_sha256')})
for key in ('datasets','kernels','source_commit','source_release_sha256'):
    assert receipt[key]==load(original/'receipt.json')[key]
operations=[]
for item in load(work/'c720-tools-derived-v28.json'):
    expected=(work/item['original']).read_text()
    for a,b in item['replacements']:
        expected=expected.replace(a,b)
    assert expected==(work/item['derived']).read_text()
    assert sha(work/item['derived'])==item['sha256']
    ast.parse(expected)
    if 'qualification-v28.py' in item['derived'] or item['derived']=='collect-c720-v28.py':
        p=subprocess.run([sys.executable,str(work/item['derived']),'not-a-registered-job'],capture_output=True,text=True)
        assert p.returncode!=0 and 'AssertionError' in p.stderr
    operations.append({'file':item['derived'],'sha256':item['sha256']})
report={'time':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),'verdict':'GO','separate_checker':True,
    'scope':'Three preregistered rescue notebooks; only job id differs. Operational ownership/path changes checked. Access and fresh launch admission remain required.',
    'preparation_receipt_sha256':sha(rescue/'receipt.json'),'registry_sha256':sha(registry),
    'source_release_sha256':sha(original/'source/release.json'),'source_commit':receipt['source_commit'],
    'jobs':checked,'operational_tools':operations,'GPU_started':False,'image_approved':False}
target=bus/'C/v27C-c720-rescue-plans-v28.json'
assert not target.exists()
target.write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'verdict':'GO','jobs':3,'operational_tools':len(operations),'runtime_changed':False}))
