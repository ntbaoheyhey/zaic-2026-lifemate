"""Independently review the source fix and exercise failure paths before release."""
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
root=Path(__file__).resolve().parents[3]
ship=root/'.worktrees/ship'
sys.path[:0]=[str(ship/'scripts'),str(ship/'src')]
from lifemate.run_io import atomic_json
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
paths=['scripts/submission_entrypoint.py','scripts/v21_release.py',
       'scripts/v22_release_entrypoint.py','scripts/v22_release_guideline.py',
       'scripts/v22_release_runtime.py','scripts/ensure_submission.py',
       'scripts/check_portal_run.py','tests/test_v27_portal_output.py']
for name in ('src/lifemate/grounding_controller.py','src/lifemate/native_agent.py','src/lifemate/pipeline.py'):
    assert (ship/name).read_bytes()==subprocess.check_output(['git','show','17eec84a224f483098595f5c8980c68b47afcb65:'+name],cwd=root)
assert hashlib.md5((root/'research/lifemate/codex-v27-single.md').read_bytes()).hexdigest()=='cac1e0324873d6ab7b17ba033b6315ee'
log=root/'work/v27/vk2-checker-tests-r02.log'
assert not log.exists()
import os
with log.open('x') as out:
    p=subprocess.run([sys.executable,'-m','unittest','test_v27_portal_output','test_v22_release_runtime','test_v22_release_entrypoint','test_v22_release_guideline','test_v21_release','test_submission_entrypoint','test_v24_release_qualification'],
        cwd=ship,env={**os.environ,'PYTHONPATH':'src:scripts:tests','LIFEMATE_DATA_ROOT':str(Path.home()/'Downloads/train+public_test')},
        stdout=out,stderr=subprocess.STDOUT,check=False)
assert p.returncode==0
full=(root/'work/v27/vk2-full-r02.log').read_text()
assert 'OK (skipped=48)' in full and 'Ran 2199 tests' in full
assert (root/'work/v27/vk2-ruff-tracked-r02.log').read_text().strip()=='All checks passed!'
assert (root/'work/v27/vk2-ruff-new-r02.log').read_text().strip()=='All checks passed!'
entry=(ship/'scripts/v22_release_entrypoint.py').read_text()
assert 'production = not (qualification_only or structure_only or cpu_smoke)' in entry
report={'time':datetime.now().astimezone().isoformat(),'verdict':'GO',
    'scope':'v27.8 F1-F3 source robustness only; K5/K5b and exact-source full634 parity still required',
    'source_sha256':{n:sha(ship/n) for n in paths},
    'generic_controller_and_model_code_unchanged':True,'controller_commit':'453ae9f1f3cafd4485cefbbfa2f75db458786f77',
    'failure_paths_tested':['unknown fields','non-ASCII safe IDs','two splits private priority','orphan CLI/notebook output','worker death','decode failure','malformed worker result','at most3 restarts','torn last line','symlink output','directory output','shell exit handling','environment construction failure continues with explicitly unknown state','final snapshot failure retains confirmed own state only without a pending call'],
    'checker_test_log_sha256':sha(log),'producer_metrics_read':False,'separate_checker':True,
    'full_suite_tests':2199,'full_suite_skipped':48,'K5_original':'FAIL reproduced before store',
    'image_approved':False,'qualification_approved':False,'new_public_data_read':False}
target=root/'outputs/handoff/v22/C/v27C-VK2-source.json'
assert not target.exists()
atomic_json(target,report)
print(json.dumps({'verdict':'GO','scope':report['scope'],'source_files':len(paths)}))
