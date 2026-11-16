"""One-shot CPU finalization of the already running frozen64 pilot."""
import json,os,subprocess,time
from pathlib import Path
from lifemate.run_io import atomic_json,timestamp
recordpath=Path('outputs/v11-r3-finalize-cpu-01.json')
assert not recordpath.exists()
record={'time':timestamp(),'pid':os.getpid(),'status':'waiting-for-existing-part3','model_job_started':False}
atomic_json(recordpath,record)
started=time.monotonic()
while True:
    if json.loads(Path('outputs/train-state.json').read_text()).get('user_paused'):
        record.update(status='paused-no-CPU-finalization',finished_at=timestamp());atomic_json(recordpath,record);raise SystemExit(0)
    state=json.loads(Path('outputs/v11-r3-pilot64-part3-01-supervisor/run.json').read_text())
    if state['status']!='running':
        if state['status']!='complete' or state.get('returncode')!=0:
            raise RuntimeError('Part3 did not successfully complete; do not collect')
        break
    if time.monotonic()-started>3600:raise TimeoutError('Existing part3 wait expired')
    time.sleep(10)
record.update(status='CPU-finalizing',started_cpu_at=timestamp());atomic_json(recordpath,record)
python='../../.venv-full/bin/python'
commands=[
 [python,'scripts/r11_collect_rationalization.py','--plan','outputs/v11-r3-pilot-plan-01.json','--parts',*[f'outputs/v11-r3-pilot64-part{i}-01' for i in range(4)],'--output','outputs/v11-r3-pilot64-final-01'],
 [python,'outputs/v11-r3-subgroup-render-audit-03.py','--source','outputs/v11-r3-pilot64-final-01','--output','outputs/v11-r3-full64-cpu-audit-01'],
 [python,'outputs/v11-r20-free-text-state-full64-02.py']
]
try:
 for index,command in enumerate(commands):
    subprocess.run(command,check=True)
    record.update(last_completed_stage=index);atomic_json(recordpath,record)
 record.update(status='complete')
except BaseException as error:
 record.update(status='failed',error=repr(error));raise
finally:
 record.update(finished_at=timestamp());atomic_json(recordpath,record)
