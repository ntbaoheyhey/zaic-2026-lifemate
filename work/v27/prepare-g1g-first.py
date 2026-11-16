"""Stage the approved F5-init seed2 first public using its checked c284 pilot."""
import json
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / 'scripts'), str(root / 'src')]
from v26a_public import prepare
from v26a_training_plan import sha

check_path = root / 'outputs/handoff/v22/C/v27C-g1g-pilot.json'
check = json.loads(check_path.read_text())
assert check['verdict'] == 'GO' and check['sources_seen'] == 284 and check['seed'] == 2
job = 'v26a-g1g-first-public-01'
launch = root / 'outputs/kaggle' / job / 'launch'
result = prepare(root, root / 'outputs/handoff/v22/A/g1/public-source-v261',
    root / 'outputs/kaggle/v26a-g1g-pilot-01/launch',
    root / 'outputs/kaggle/v25a-f4-0163eab2c0-both-01/launch/plan.local.json',
    [root / 'work/v26a/public-input-copy-v261/input' / part / 'manifest.json' for part in ('public-input', 'p1-public-input')],
    launch, root / 'work/v27/checker/g1g-pilot/pilot.json',
    root / 'work/v27/checker/g1g-pilot/parent.json')
receipt = {'time': datetime.now().astimezone().isoformat(), 'job': job,
    'status': 'SEALED_AWAIT_SEPARATE_CHECKER', 'result': result,
    'pilot_checker_sha256': sha(check_path), 'plan_sha256': sha(launch / 'plan.local.json'),
    'earlier_A152_policy': 'Exact seed2 pilot date-only comparison; recovery+date matched A152 remains pending.',
    'new_training_arm': False, 'GPU_started': False, 'account_preferred': 'acc16'}
(root / 'work/v27/g1g-first-preparation.json').write_text(json.dumps(receipt, indent=2) + '\n')
print(json.dumps({'job': job, 'status': receipt['status']}))
