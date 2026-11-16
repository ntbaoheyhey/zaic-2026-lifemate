import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, 'scripts')
from autopilot_state import atomic_write, now
from launch_job import process_identity
from reserve_g1_pair import command_fingerprint

V=Path('.codex-orchestrator/verification/T008-candidate-01')
load=lambda p:json.loads(Path(p).read_text())
s=load('outputs/autopilot-state.json')
plan=load('research/lifemate/g1-confirmation-plan-01.json')
head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
assert (V/'control-remote.log').read_text().split()[0] == head
assert not subprocess.check_output(['git','status','--porcelain'],text=True).strip()
assert subprocess.check_output(['git','branch','--show-current'],text=True).strip() == 'codex/lifemate-autopilot'
assert s['status'] == 'running' and not s['user_paused'] and not Path('.codex-orchestrator/STOP').exists()
assert s['dev_b_uses'] == 2 and s['validation_uses'] == 0 and not s['running_jobs']
assert s['g1_confirmation']['members']['control']['status'] == 'complete-evaluated'
assert all(process_identity(p) is None for p in [44118,44121])
assert load(V/'control-integrity.json')['passed']
assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==h for p,h in plan['source_sha256'].items())
assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==h for p,h in load(V/'before.json')['protected'].items())
events=[json.loads(l) for l in Path('research/lifemate/experiments.jsonl').read_text().splitlines()]
for role,m in plan['members'].items():
    assert command_fingerprint(m['command']) == s['reserved_runs'][m['id']]['fingerprint'] == plan['reservation_fingerprints'][role]
    assert sum(e['id']==m['id']+'-reservation' for e in events)==1
assert sum(e['id']==plan['members']['control']['id'] for e in events)==1
assert not any(Path('outputs').glob('g1-c1-dev-b-gold-01*'))
processes=subprocess.check_output(['ps','-axo','pid,ppid,lstart,command'],text=True)
(V/'processes-prelaunch.txt').write_text(processes)
tokens=['lifemate.cli infer','scripts/launch_job.py','scripts/detach_job.py','scripts/transcribe_training.py','mlx_lm.lora']
assert not any(any(t in line for t in tokens) for line in processes.splitlines())
m=plan['members']['candidate']
supervisor=['.venv-full/bin/python','scripts/launch_job.py','--id',m['id'],'--partition','dev-B','--purpose','g1-confirmation','--log','outputs/logs/g1-c1-dev-b-gold-01-worker.log','--output','outputs/g1-c1-dev-b-gold-01.jsonl','--',*m['command']]
command=['.venv-full/bin/python','scripts/detach_job.py','--id',m['id'],'--supervisor-log','outputs/logs/g1-c1-dev-b-gold-01-supervisor.log','--',*supervisor]
atomic_write(V/'candidate-command.json',{'at':now(),'head':head,'command':command,'supervisor_command':supervisor,'inference_command':m['command']})
result=subprocess.run(command,check=False)
raise SystemExit(result.returncode)
