"""Wait for P anchor then launch only the first frozen R7 arm; inspect before more."""
import json,os,shutil,subprocess,time
from pathlib import Path
from lifemate.run_io import atomic_json,timestamp
from r11_rationalize import digest
planpath=Path('outputs/v11-r7-launch-plan-04.json');plan=json.loads(planpath.read_text());arm=plan['arms'][1]
recordpath=Path('outputs/v11-r7-second-arm-queue-01.json');assert not recordpath.exists()
record={'time':timestamp(),'pid':os.getpid(),'status':'waiting-Panchor-audio-release','job':arm['job'],'plan_sha256':digest(planpath),'maximum_wait_seconds':7200}
atomic_json(recordpath,record)
start=time.monotonic()
try:
 while Path('outputs/handoff/mac-model.lockdir').exists():
  if json.loads(Path('outputs/train-state.json').read_text()).get('user_paused'):raise RuntimeError('Rpaused;no launch')
  if time.monotonic()-start>7200:raise TimeoutError('R7 queue expired;no launch')
  time.sleep(20)
 assert not json.loads(Path('outputs/train-state.json').read_text()).get('user_paused')
 last=json.loads(Path('outputs/handoff/mac-model.json').read_text())
 assert last['job']=='v11-p-main-anchor-audio152-01' and last['status']=='released' and last.get('returncode')==0,last
 assert shutil.disk_usage('.').free>=120*2**30
 assert digest(planpath)==record['plan_sha256']
 for path,sha in plan['input_sha256'].items():assert digest(path)==sha,path
 assert json.loads(Path('outputs/v11-r3-pilot64-final-01/report.json').read_text())['samples']==64
 assert not Path(arm['output']).exists() and not Path(arm['supervisor']).exists()
 command=['../../.venv-full/bin/python','scripts/r11_mac_job.py','--job',arm['job'],'--output',arm['supervisor'],'--seconds',str(arm['maximum_seconds']),'--',*arm['command']]
 child=subprocess.Popen(command)
 record.update(status='supervisor-started',supervisor_pid=child.pid,started_at=timestamp(),command=command);atomic_json(recordpath,record)
 code=child.wait();record.update(status='complete' if code==0 else 'failed',returncode=code)
except BaseException as error:
 record.update(status='failed-before-or-during-first-arm',error=repr(error));raise
finally:
 record.update(finished_at=timestamp());atomic_json(recordpath,record)
