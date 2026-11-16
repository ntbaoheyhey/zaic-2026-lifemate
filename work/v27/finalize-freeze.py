"""Register the already independently checked controller/config at its cutoff."""
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root/'scripts'),str(root/'src')]
from autopilot_state import locked
from lifemate.run_io import atomic_json
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
now = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
assert now >= datetime.fromisoformat('2026-11-15T21:00:00+07:00')
bus = root/'outputs/handoff/v22'
source = root/'work/v27/freeze/selection.json'
row = load(source)
check_path = bus/'C/v27C-controller-freeze.json'
check = load(check_path)
assert check['verdict']=='GO' and sha(source)==check['selection_sha256']
assert row['per_model_default_configs']==check['per_model_default_configs']
for name,pin in check['packaging_source_sha256'].items():
    assert sha(root/'.worktrees/ship'/name)==pin
row.update(time=now.isoformat(),status='FROZEN',code_frozen=True,
    C2_review=str(check_path.relative_to(root)),C2_review_sha256=sha(check_path),
    C2_verdict='GO',flags={k:row['default_config'][k] for k in row['flag_names']},
    max_recovery_calls=3,final_image_selected=False,
    scope='Frozen453ae9f1 generic controller; F4/F5 recovery only, G1 recovery plus date. Existing17eec84a production plumbing and raw Proof1-pre retained. Config values may change; no controller code changes after cutoff.')
with locked(bus/'D2B.json'):
    data=load(bus/'D2B.json')
    assert not data['controller_freeze'].get('code_frozen'), 'Preserve existing frozen contract'
    data.setdefault('v27_controller_freeze_history',[]).append(data['controller_freeze'])
    data['controller_freeze']=row
    data['updated_at']=now.isoformat()
    atomic_json(bus/'D2B.json',data)
done=bus/'v27-V6.done'
assert not done.exists()
atomic_json(done,{'time':now.isoformat(),'status':'DONE','controller_commit':row['commit'],
    'source_commit':row['source_commit'],'C2':row['C2_review'],'C2_sha256':sha(check_path),
    'controller_freeze_sha256':hashlib.sha256(json.dumps(row,sort_keys=True).encode()).hexdigest()})
with locked(bus/'RESULTS.jsonl'):
    with (bus/'RESULTS.jsonl').open('a') as f:
        f.write(json.dumps({'time':now.isoformat(),'session':'V27','metric':'controller-freeze-C2-independent',
            'job':'v27-controller-freeze','verdict':'GO','commit':row['commit'],
            'source_commit':row['source_commit'],'checker':row['C2_review'],'checker_sha256':sha(check_path)})+'\n')
print(json.dumps({'status':'FROZEN','commit':row['commit'],'C2':'GO','time':now.isoformat()}))
