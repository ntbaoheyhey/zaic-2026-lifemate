"""Re-derive the bounded G1e recovery from raw ERROR receipts and transport."""
import base64
import hashlib
import json
import subprocess
import sys
import zlib
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(root/'scripts'),str(root/'src')]
from lifemate.run_io import atomic_json
from v22_assets import expand_assets
from v22_training import fingerprint
from v26a_kaggle import sealed, current_review
from v26a_score import pilot_gate
from v27a_timecap import timecap_evidence

load = lambda path: json.loads(Path(path).read_text())
sha = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
job = 'v26a-g1e-final-02'
launch = root/'outputs/kaggle'/job/'launch'
parent_launch = root/'outputs/kaggle/v26a-g1e-final-01/launch'
parent, parent_pre, _ = sealed(parent_launch)
plan, pre, _ = sealed(launch)
current_review(root, plan)
raw = parent_launch.parent/'collected'
marker = timecap_evidence(parent,raw)
assert plan['v27_timecap_recovery'] == marker
assert plan['config']['charged_seconds'] == marker['charged_seconds']
diagnosis = load(root/'outputs/handoff/v22/C/v27C-g1e-timecap-diagnosis.json')
assert diagnosis['verdict']=='DIAGNOSIS_VERIFIED' and diagnosis['producer_numbers_read'] is False
assert diagnosis['remaining_seconds']==marker['remaining_seconds']
total = 0.0
for record in diagnosis['history']:
    directory = root/'outputs/kaggle'/record['job']
    assert sha(directory/'launch/plan.local.json') == record['plan_sha256']
    assert sha(directory/'collected/collection.json') == record['collection_sha256']
    collection = load(directory/'collected/collection.json')
    for name,pin in collection['files_sha256'].items():
        path=(directory/'collected'/name).resolve()
        assert path.is_relative_to((directory/'collected').resolve()) and sha(path)==pin
    assert load(directory/'launch/plan.local.json')['config'].get('charged_seconds',0) == total
    total += load(directory/'collected/wall-result.json')['elapsed_seconds']
assert total == plan['config']['charged_seconds'] and plan['hard_wall_seconds']==int(14*3600-total)==4113
original=expand_assets(parent,parent_launch.parent/'shared-assets')
expanded=expand_assets(plan,launch.parent/'shared-assets')
changed={key for key in original['pins'].keys()|expanded['pins'].keys()
         if original['pins'].get(key)!=expanded['pins'].get(key)}
assert changed=={'scripts/v26a_training_worker.py'}
for name,raw64 in expanded['files'].items():
    rawbytes=base64.b64decode(raw64,validate=True)
    assert hashlib.sha256(rawbytes).hexdigest()==expanded['pins'][name]
    if name not in changed:
        assert rawbytes==base64.b64decode(original['files'][name],validate=True)
cfg={k:v for k,v in expanded['config'].items() if k not in {'job','charged_seconds','prior_probes'}}
oldcfg={k:v for k,v in original['config'].items() if k not in {'job','charged_seconds','prior_probes'}}
assert cfg==oldcfg
assert fingerprint(cfg['arm'],cfg['pool_pins'])==load(raw/'fit/checkpoints/c00002472/training.json')['state']['fingerprint']
assert plan['resume']['next_position']=={'epoch':0,'cursor':2472,'sources_seen':2472}
assert plan['resume']['receipt_sha256']==sha(raw/'fit/checkpoints/c00002472/resume-receipt.json')
assert plan['defer_a152'] is True and plan['mode']=='continuation'
pilot=load(root/'outputs/handoff/v22/A/g1/g1e-pilot04-a152-score.json')
baseline=load(root/'outputs/handoff/v22/A/g1/f4-date-a152-score.json')
assert pilot_gate(pilot,baseline)==plan['pilot_gate']==parent['pilot_gate']
commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
worker=subprocess.check_output(['git','show',commit+':scripts/v26a_training_worker.py'],cwd=root)
assert (launch/'input/v22-worker.py').read_bytes()==worker==base64.b64decode(expanded['files']['scripts/v26a_training_worker.py'])
assert zlib.decompress((launch/'input/v22-plan.zlib').read_bytes())==(launch/'plan.local.json').read_bytes()
assert 'Ran 2154 tests' in (root/'work/v27/g1e-recovery-full-tests-r02.log').read_text()
assert 'OK (skipped=50)' in (root/'work/v27/g1e-recovery-full-tests-r02.log').read_text()
assert (root/'work/v27/g1e-recovery-ruff-tracked.log').read_text().strip()=='All checks passed!'
target=root/'outputs/handoff/v22/C/v27C-g1e-recovery-plan.json'
assert not target.exists()
result={'time':datetime.now().astimezone().isoformat(),'job':job,'verdict':'GO',
 'scope':'One exact finite G1e c2472 recovery within original14h; standalone matched A152 and final checkpoint checker required.',
 'plan_sha256':sha(launch/'plan.local.json'),'parent_collection_sha256':sha(raw/'collection.json'),
 'resume_receipt_sha256':plan['resume']['receipt_sha256'],'charged_seconds_recomputed':total,
 'hard_wall_seconds':4113,'sources_remaining':128,'source_commit':commit,
 'worker_sha256':hashlib.sha256(worker).hexdigest(),'expanded_payload_files_rehashed':len(expanded['pins']),
 'optimizer_rng_cursor_preserved':True,'training_recipe_and_data_identical':True,
 'matched_A152_required':True,'producer_metrics_read':False,'failed_claim_relabelled':False}
atomic_json(target,result)
print(json.dumps(result))
