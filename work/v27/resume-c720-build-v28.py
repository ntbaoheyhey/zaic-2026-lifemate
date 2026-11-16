"""One diagnosed cached retry; preserve original failure and unchanged build code."""
import hashlib
import json
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
root=Path(__file__).resolve().parents[2]
out=root/'outputs/release/v27-g1d-c720'
failed=out/'final-build-v279'
retained=out/'final-build-v279-attempt01-disk-cancel'
load=lambda p:json.loads(p.read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
cleanup=root/'work/v27/c720-image-space-v28/check.json'
assert load(cleanup)['verdict']=='GO' and load(cleanup)['separate_checker']
assert load(failed/'disk-cancellation-v28.json')['build_terminal']
assert not retained.exists() and not (failed/'image.json').exists()
assert set(p.name for p in failed.iterdir())=={'plan.json','build.log','disk-cancellation-v28.json'}
assert not (root/'outputs/handoff/mac-model.lockdir').exists()
assert not subprocess.check_output(['docker','ps','-q']).strip()
free=shutil.disk_usage(root).free/2**30
assert free>=95
seal=root/'outputs/handoff/v22/C/v27C-c720-seal-v279.json'
assert load(seal)['verdict']=='GO'
assert sha(out/'context-v279/release.json')==load(seal)['release_sha256']
receipt={'time':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),'attempt':2,
         'reason':'Previous image-layer export canceled to stop disk-floor violation; scoped approved cleanup completed.',
         'free_gib':free,'cleanup_checker_sha256':sha(cleanup),'original_build_script_sha256':sha(root/'work/v27/build-c720-v279.py'),
         'retained_attempt':str(retained.relative_to(root)),'source_and_weights_changed':False}
marker=root/'work/v27/c720-build-r02-started-v28.json'
with marker.open('x') as f:
    json.dump(receipt,f,indent=2)
    f.write('\n')
failed.rename(retained)
now=root/'outputs/handoff/v22/V27-NOW.md'
lines=now.read_text().splitlines()
lines[0]=receipt['time']+' v28 ACTIVE: C720_BUILD_ATTEMPT2_RUNNING; exact frozen context; first disk-cancel attempt retained.'
now.write_text('\n'.join(lines)+'\n')
print(json.dumps(receipt),flush=True)
subprocess.run([sys.executable,str(root/'work/v27/build-c720-v279.py'),'--execute'],cwd=root,check=True)
