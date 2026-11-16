import os,subprocess,sys,json
from pathlib import Path
root=Path.cwd();out=root/'outputs/release/v27-g1d-c720/final-build-v279'
env=dict(os.environ,PYTHONPATH=str(root/'.worktrees/ship/work/v24b')+':'+str(root/'.worktrees/ship/scripts')+':'+str(root/'.worktrees/ship/src'))
def run(name,cmd):
 with (out/name).open('x') as f:subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,env=env,check=True)
assert json.loads((out/'K1.json').read_text())['verdict']=='PASS'
assert json.loads((root/'outputs/handoff/v22/C/v27C-c720-final-output-contract-v279.json').read_text())['verdict']=='GO'
try:
 run('cpu-vm-prepare.log',[sys.executable,'work/v27/c720-vm-v279.py','prepare'])
 run('cpu-driver.log',[sys.executable,'work/v27/c720-cpu3-v279.py'])
finally:
 p=out/'cpu3-vm-memory-adjustment.json'
 if p.exists() and not json.loads(p.read_text()).get('restored_at') and not (out/'export-active.json').exists():
  run('cpu-vm-restore.log',[sys.executable,'work/v27/c720-vm-v279.py','restore'])
