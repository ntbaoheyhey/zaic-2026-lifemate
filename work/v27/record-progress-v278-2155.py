"""Record this bounded operational wave without changing model selection."""
import hashlib
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / 'scripts'), str(root / 'src')]
from autopilot_state import locked
from lifemate.run_io import atomic_json

load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
stamp = datetime.now().astimezone().isoformat()
bus = root / 'outputs/handoff/v22'
diagnosis_path = bus / 'C/v27C-g1e02-diagnosis-v278-r02.json'
diagnosis = load(diagnosis_path)
assert diagnosis['verdict'] == 'DIAGNOSIS_VERIFIED' and diagnosis['separate_checker']
frozen_path = bus / 'C/v27C-S3-frozen-verifier-v278.json'
frozen = load(frozen_path)
assert frozen['verdict'] == 'GO' and frozen['separate_checker']
public_path = bus / 'C/v27C-v26a-soup-g1a-g1c-public-02-delivery-v277.json'
public = load(public_path)
assert public['verdict'] == 'GO' and public['delivery_verdict'] == 'NO-GO'
assert public['kit_validation']['samples'] == 634 and public['kit_validation']['kit_validation_exit'] == 0
records = [
    {'time': stamp, 'session': 'V27', 'job': diagnosis['job'],
     'metric': 'terminal-setup-diagnosis-independent', 'verdict': diagnosis['verdict'],
     'checker': str(diagnosis_path.relative_to(root)), 'checker_sha256': sha(diagnosis_path),
     'terminal_exception': diagnosis['terminal_exception'],
     'remaining_original_14h_seconds': diagnosis['remaining_original_14h_seconds'],
     'training_started': False, 'recovery_launch_GO': False,
     'recovery_user_scope': 'Already authorized if exact transport and original-budget completion are independently proven.'},
    {'time': stamp, 'session': 'V27', 'job': 'v27-S3-frozen-verifier',
     'metric': 'frozen-source-verifier-independent', 'verdict': 'GO',
     'checker': str(frozen_path.relative_to(root)), 'checker_sha256': sha(frozen_path),
     'release_sha256': frozen['release_sha256'], 'model_loaded': False,
     'GPU_parity': False, 'production_seal': False, 'VK2_done': False},
]
with locked(bus / 'RESULTS.jsonl'):
    prior = [json.loads(s) for s in (bus / 'RESULTS.jsonl').read_text().splitlines() if s.strip()]
    with (bus / 'RESULTS.jsonl').open('a') as stream:
        for record in records:
            if not any(r.get('job') == record['job'] and r.get('metric') == record['metric'] for r in prior):
                stream.write(json.dumps(record) + '\n')
with locked(bus / 'A2B.json'):
    data = load(bus / 'A2B.json')
    winner = data.get('final_llm')
    data.setdefault('v27_final_wave', {})['g1e02_diagnosis'] = records[0]
    data['updated_at'] = stamp
    assert data.get('final_llm') == winner
    atomic_json(bus / 'A2B.json', data)
scripts = ['seal-s3-v278.py', 'checker/s3-seal-v278.py', 'build-s3-final-v278.py', 'run-k5-final-v278.py']
with locked(bus / 'B2A.json'):
    data = load(bus / 'B2A.json')
    s1b = data['s1b_portal_test']
    s1b.setdefault('handoff_time', s1b['time'])
    s1b.update(time=s1b['portal_time'], stdout_available=False,
               stdout_answer='User confirms no portal logs.', reminders_stopped=True,
               submit_instructions='Superseded by portal FAIL20:55; no S1b upload reminder or new portal attempt. VK2 fixes must pass on S3.')
    data['s3_v278_progress'].update(time=stamp,
        frozen_verifier_checker=str(frozen_path.relative_to(root)),
        frozen_verifier_checker_sha256=sha(frozen_path),
        finish_operations={str(Path('work/v27') / p): sha(root / 'work/v27' / p) for p in scripts},
        finish_operations_success_paths_exercised=False,
        missing_parity_guard_test='PASS; no context mutation',
        final_image_K5='PENDING', final_image_K5b='PENDING',
        VK2_done=False, sealed=False, uploadable=False)
    data['updated_at'] = stamp
    atomic_json(bus / 'B2A.json', data)
reclamation = load(root / 'work/v27/b22-rehearsal-tar-reclamation.json')
archive = root / reclamation['deleted']
assert not archive.exists()
tombstone = Path(str(archive) + '.DELETED.json')
if not tombstone.exists():
    atomic_json(tombstone, {**reclamation, 'recorded_at': stamp,
        'action_this_turn': 'Added missing sibling tombstone from prior18:29 deletion receipt; no bytes deleted.',
        'recovery': 'Rebuild from retained rehearsal context and canonical F4/WPL weights; previous rehearsal image also removed21:38.',
        'prior_receipt_sha256': sha(root / 'work/v27/b22-rehearsal-tar-reclamation.json')})
state = root / 'outputs/release/v27-s3/STATE.md'
with state.open('a') as stream:
    stream.write(f'\n{stamp}: Frozen packaged entrypoint independently verifies all source/model pins, eligibility and parameter limits in qualification mode; no model loaded. Finishing scripts are compiled, with missing-parity guard exercised. Successful final seal/build/K5 paths remain unexercised. No VK2 DONE, archive or C4 approval. See work/v27/README-v278-next.md. Free disk{shutil.disk_usage(root).free/2**30:.2f}GiB. B22 rehearsal tar was already deleted18:29; its image21:38; do not count those bytes again.\n')
learn = root / 'research/lifemate/v27-LEARN.md'
with learn.open('a') as stream:
    stream.write('- S3 finishing21:55: reuse v24_release_seal.qualification/seal and the B22 CUDA-base build; separate checker reconstructs the expected sealed manifest and calls the frozen entrypoint with sealed mode. A qualification-only verifier cannot validate an already sealed manifest. Gate: independent complete raw634/317 parity plus timing before seal, then exact final-image K5/K5b,CPU3,K1-K3 and C4. Missing-parity dry check made no changes.\n')
    stream.write('- G1e02 terminal21:47: independently rehashed raw logs show model setup timed out after122.295730882s because effective calendar budget1550.496681452s was already below the worker1800s reserve. Missing failed-source attachment is a separate unresolved failure. Original14h remainder3991.126965776006s; no new checkpoint or blind retry. Use diagnosis-v278-r02; r01 approximate timestamp retained as superseded.\n')
    stream.write('- Kaggle deep inventory21:53: complete acc17 inventory has39 notebooks and0 active. Acc1 status enumeration then returned HTTP429. Installed official KaggleApi._get_retry_after_delay/with_retry documents honoring Retry-After and backoff; do not immediately repeat exhaustive inventories. Complete owned-claim/quota snapshot21:50 remains available; no launches or claims were changed by the deeper scan.\n')
with locked(bus / 'V27-NOW.md'):
    lines = (bus / 'V27-NOW.md').read_text().splitlines()
    lines[0] = stamp + ' v27.8 ACTIVE, operations resumed; pause void; VK2 before S3 build'
    index = next(i for i, line in enumerate(lines) if line.startswith('| Account'))
    lines[index:index] = [
        'Frozen S3 packaged verifier: producer and independent checker PASS, source/model/eligibility pins verified; no model loaded and no seal. work/v27/README-v278-next.md holds finishing commands.',
        'Inventory429: complete acc17 scan21:51 found0active; next acc1 exhaustive scan hit429. Preserve partial log work/v27/idle-inventory-v278-2152.log; back off exhaustive scans, do not relaunch jobs. Last complete20-account claim/quota snapshot21:50.',
        'B22 correction: NOT-FOR-SUBMISSION tar was removed18:29 under V7; image removed21:38. Both receipts/context/weights retained; sibling tar tombstone restored from historical receipt. No cleanup bytes claimed this turn.',
    ]
    (bus / 'V27-NOW.md').write_text('\n'.join(lines) + '\n')
print(json.dumps({'time': stamp, 'recorded_results': len(records),
    'soup_ac_delivery': public['delivery_verdict'], 'budget_remaining': 27,
    'frozen_verifier': 'GO', 'VK2_done': False, 'archive_sealed': False,
    'disk_free_gib': shutil.disk_usage(root).free/2**30}))
