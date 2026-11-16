"""Launch the frozen R6 pair only after both prior gates and runtime checks."""
import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from render_fewshot_training import verify_paths
from r11_rationalize import digest
from lifemate.run_io import atomic_json,timestamp

plan_path=Path('outputs/v11-r6-agent-train16-plan-01.json')
plan=json.loads(plan_path.read_text());verify_paths(plan['input_sha256'])
assert not Path('outputs/handoff/mac-model.lockdir').exists()
assert not Path('outputs/handoff/disk-cleanup.lockdir').exists()
assert shutil.disk_usage('.').free>=120*2**30
assert json.loads(Path('outputs/train-state.json').read_text())['user_paused'] is False
assert json.loads(Path(plan['r5_decision']).read_text())['status']=='complete-both-predetermined-checkpoints'
phase1=json.loads(Path(plan['phase1_report']).read_text())
assert phase1['status']=='complete' and phase1['oracle_recovered_word_errors']>0 and phase1['samples']==16
assert phase1['plan_sha256']==digest('outputs/v11-r6-asr-pair-train16-plan-02.json')
assert json.loads(Path('outputs/v11-r38-agent-cpu2-01/report.json').read_text())['status']=='PASS'
llm,asr=[a['conservative_elements_including_auxiliary'] for a in plan['model_tensor_audits']]
assert llm<5_000_000_000 and llm+asr<6_000_000_000
job=plan['job']; supervisor=Path('outputs')/(job+'-supervisor')
receipt=Path('outputs')/(job+'-launch.json');log=Path('outputs')/(job+'-launch.log')
assert not any(p.exists() for p in [supervisor,receipt,log,Path(plan['output'])])
command=['../../.venv-full/bin/python','scripts/r11_mac_job.py','--job',job,'--output',str(supervisor),'--seconds',str(plan['supervisor_seconds']),'--','../../.venv-full/bin/python','outputs/v11-r6-run-agent-01.py']
env=dict(os.environ,PYTHONPATH=plan['runtime_pythonpath'],TOKENIZERS_PARALLELISM='false')
with log.open('x') as handle:
    process=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=handle,stderr=subprocess.STDOUT,env=env,start_new_session=True)
atomic_json(receipt,{'time':timestamp(),'pid':process.pid,'job':job,'command':command,'plan_sha256':digest(plan_path),'phase1_report_sha256':digest(plan['phase1_report']),'status':'launched'})
time.sleep(1)
assert process.poll() is None,log.read_text()[-2000:]
owner=json.loads(Path('outputs/handoff/mac-model.lockdir/owner.json').read_text())
assert owner['pid']==process.pid and owner['job']==job and owner['session']=='R'
print(json.dumps({'job':job,'pid':process.pid,'lock_verified':True}))
