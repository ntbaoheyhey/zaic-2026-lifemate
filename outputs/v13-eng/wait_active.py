import json,subprocess,sys,time
from pathlib import Path
last=None
while True:
 result=subprocess.run([sys.executable,'outputs/v13-eng/check_active.py'],capture_output=True,text=True,timeout=59)
 if result.returncode:
  print(json.dumps({'event':'monitor_error','returncode':result.returncode,'error_type':result.stderr.splitlines()[-1] if result.stderr else 'unknown'}),flush=True)
  break
 state=json.loads(result.stdout.strip().splitlines()[-1])
 bucket=state['T005']['completed_slots']//5
 changed=last is None or last!=(bucket,state['T005']['status'],state['T007'])
 if changed or state['queried'] or state['new_inbox_items']:
  print(json.dumps(state),flush=True)
 if state['new_inbox_items'] or state['T005']['status']!='running' or state['T007']!='RUNNING':
  break
 last=(bucket,state['T005']['status'],state['T007'])
 time.sleep(30)
