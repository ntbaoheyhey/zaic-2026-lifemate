import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, 'scripts')
from autopilot_state import atomic_write, now
from launch_job import active
from reserve_g1_pair import command_fingerprint

V = Path('.codex-orchestrator/verification/T008-launch-01')
plan = json.loads(Path('research/lifemate/g1-confirmation-plan-01.json').read_text())
state = json.loads(Path('outputs/autopilot-state.json').read_text())
assert not state['running_jobs'] and not any(active(j) for j in state['running_jobs'])
assert state['dev_b_uses'] == 2 and state['validation_uses'] == 0
assert not Path('.codex-orchestrator/STOP').exists() and not state['user_paused']
assert not subprocess.check_output(['git','status','--porcelain'],text=True).strip()
assert subprocess.check_output(['git','branch','--show-current'],text=True).strip() == 'codex/lifemate-autopilot'
head = subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
assert Path(V / 'reservation-remote.log').read_text().split()[0] == head
for role, member in plan['members'].items():
    assert command_fingerprint(member['command']) == state['reserved_runs'][member['id']]['fingerprint'] == plan['reservation_fingerprints'][role]
    stem = Path(member['command'][-1]).stem
    assert not any(Path('outputs').glob(stem + '*'))
before = json.loads((V / 'before.json').read_text())
for name, expected in before['protected_hashes'].items():
    assert hashlib.sha256(Path(name).read_bytes()).hexdigest() == expected
journal = [json.loads(line) for line in Path('research/lifemate/experiments.jsonl').read_text().splitlines()]
for name in [plan['pair_id']] + [m['id'] for m in plan['members'].values()]:
    assert sum(e['id'] == name+'-reservation' for e in journal) == 1
processes = subprocess.check_output(['ps','-axo','pid,ppid,lstart,command'],text=True)
(V / 'processes-prelaunch.txt').write_text(processes)
suspects = [line for line in processes.splitlines() if any(token in line for token in ['lifemate.cli infer', 'scripts/transcribe_training.py', 'scripts/launch_job.py', 'scripts/detach_job.py', 'mlx_lm.lora'])]
assert not suspects, suspects
member = plan['members']['control']
supervisor = ['.venv-full/bin/python','scripts/launch_job.py','--id',member['id'],'--partition','dev-B','--purpose','g1-confirmation','--log','outputs/logs/g1-control-dev-b-gold-01-worker.log','--output','outputs/g1-control-dev-b-gold-01.jsonl','--',*member['command']]
command = ['.venv-full/bin/python','scripts/detach_job.py','--id',member['id'],'--supervisor-log','outputs/logs/g1-control-dev-b-gold-01-supervisor.log','--',*supervisor]
atomic_write(V / 'control-command.json', {'at':now(),'head':head,'command':command,'supervisor_command':supervisor,'inference_command':member['command']})
result = subprocess.run(command,check=False)
raise SystemExit(result.returncode)
