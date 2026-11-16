"""Serialize each complete S3 admission, push, sharing and receipt."""
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
root=Path(__file__).resolve().parents[2]
work=root/'outputs/release/v26-s2-pre/qualification-preparation-v278'
receipt=json.loads((work/'receipt.json').read_text())
review=json.loads((root/'outputs/handoff/v22/C/v27C-S2-parity-plans-v278.json').read_text())
assert review['verdict']=='GO'
assert (root/'work/v27/s2-dependency-access-v278/complete.json').exists()
for row in receipt['jobs']:
    job=row['job']
    log=root/'work/v27'/('launch-'+job+'.log')
    assert not log.exists(), 'Reconcile an existing launch; never repeat automatically'
    print(json.dumps({'time':datetime.now().astimezone().isoformat(),'job':job,'phase':'admission_started'}),flush=True)
    with log.open('x') as output:
        result=subprocess.run([sys.executable,str(root/'work/v27/launch-s2-parity-v278.py'),job],
                              cwd=root,stdout=output,stderr=subprocess.STDOUT,check=False)
    print(json.dumps({'time':datetime.now().astimezone().isoformat(),'job':job,'returncode':result.returncode}),flush=True)
    if result.returncode:
        raise SystemExit(result.returncode)
