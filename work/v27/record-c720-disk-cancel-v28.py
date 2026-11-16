"""Record the observed terminal cancellation and release only its stale lock."""
import hashlib
import json
import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
root=Path(__file__).resolve().parents[2]
build=root/'outputs/release/v27-g1d-c720/final-build-v279'
load=lambda p:json.loads(p.read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for pid in (71094,71222,71225):
    try:
        os.kill(pid,0)
    except ProcessLookupError:
        pass
    else:
        raise AssertionError(f'PID still exists: {pid}')
assert not subprocess.check_output(['docker','ps','-q']).strip()
assert not (build/'image.json').exists()
assert '#18 CANCELED' in (build/'build.log').read_text()
assert 'exit status 130' in (root/'work/v27/build-c720-v28.log').read_text()
lock=root/'outputs/handoff/mac-model.lockdir'
owner=load(lock/'owner.json')
assert owner['pid']==71094 and owner['operation']=='c720-image-build'
now=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
record={'time':now,'status':'CANCELED_FOR_DISK_FLOOR','build_terminal':True,
        'session':3781,'exit_code':130,'no_image_or_archive':True,
        'last_pre_cancel_free_gib':84544464/2**20,'observed_shutdown_free_gib':82816692/2**20,
        'disk_floor_crossed_during_shutdown':True,'free_gib_now':shutil.disk_usage(root).free/2**30,
        'build_log_sha256':sha(build/'build.log'),'host_log_sha256':sha(root/'work/v27/build-c720-v28.log'),
        'old_lock_owner':owner,'old_owner_pid_and_children_absent':True,
        'next':'Explicit scoped deletion approval; cleanup; archive failed attempt directory; one unchanged-script cached retry.'}
with (build/'disk-cancellation-v28.json').open('x') as f:
    json.dump(record,f,indent=2)
    f.write('\n')
(lock/'owner.json').unlink()
lock.rmdir()
path=root/'outputs/handoff/v22/V27-NOW.md'
lines=path.read_text().splitlines()
lines[0]=now+' v28 ACTIVE: BUILD_TERMINAL_DISK_CANCEL; awaiting explicit2image cleanup approval; no c720 image/archive.'
lines=[x for x in lines if not x.startswith(('Seal and separate checker GO','Disk observed'))]
lines.insert(8,'Build3781 stopped11:58 exit130 during image export for disk; original logs preserved, stale lock safely released. Floor80 crossed to78.98GiB during shutdown, then recovered97.85GiB. Cleanup plan work/v27/c720-image-space-v28/plan.json awaits explicit approval; no deletion yet. Do not run refresh-c720-now-v28.py (old stage detector).')
lines.insert(9,'Next: if approved remove exactly failed S1b/S3-staging images and reclaim free VM blocks; then archive final-build-v279 as final-build-v279-attempt01-disk-cancel and run unchanged build-c720-v279.py once. Preserve seal/context and all original evidence. Then K5/static/CPU3/export/K3/C4.')
path.write_text('\n'.join(lines)+'\n')
readme=root/'work/v27/README-c720-v279.md'
readme.write_text('V28 DISK OVERRIDE '+now+': build3781 terminal canceled exit130 for disk. No image. See V27-NOW and disk-cancellation-v28.json. Explicit2image cleanup approval pending; no blind retry. One diagnosed cached continuation only after space restored, archiving old failed build directory first.\n'+readme.read_text())
print(json.dumps(record))
