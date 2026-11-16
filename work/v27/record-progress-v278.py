"""Publish checked progress without changing winner or runtime qualification."""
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
bus = root / 'outputs/handoff/v22'
stamp = datetime.now().astimezone().isoformat()
image_path = root / 'outputs/release/v27-s3/staging-build-v278/image.json'
image = load(image_path)
checker_path = bus / 'C/v27C-S3-preseal-output-contract.json'
checker = load(checker_path)
assert checker['verdict'] == 'GO' and checker['image_id'] == image['image_id']
assert not image['sealed'] and not checker['final_image_approved'] and not checker['VK2_done']
with locked(bus / 'B2A.json'):
    data = load(bus / 'B2A.json')
    data['s1b_portal_test'].update(stdout_available=False, stdout_answer='User confirms no portal logs.', reminders_stopped=True)
    data['s3_v278_progress'] = {'time': stamp, 'source_commit': image['source_commit'],
        'stage': 'CORRECTED_SOURCE_STAGING_IMAGE_OUTPUT_FALLBACK_CHECKED',
        'image_id': image['image_id'], 'image_receipt': str(image_path.relative_to(root)),
        'checker': str(checker_path.relative_to(root)), 'checker_sha256': sha(checker_path),
        'preseal_K5': 'PASS', 'preseal_K5b': 'PASS', 'dossier': 'GO13stages1959sourcefiles',
        'final_image_K5': 'PENDING', 'final_image_K5b': 'PENDING', 'P50_P30_notebook': 'RUNNING',
        'VK2_done': False, 'sealed': False, 'uploadable': False, 'final_llm_changed': False}
    data['updated_at'] = stamp
    atomic_json(bus / 'B2A.json', data)
record = {'time': stamp, 'session': 'V27', 'job': 'v27-S3-preseal-output',
    'metric': 'preseal-no-argument-output-contract', 'verdict': 'GO',
    'image_id': image['image_id'], 'source_commit': image['source_commit'],
    'checker': str(checker_path.relative_to(root)), 'checker_sha256': sha(checker_path),
    'K5': 'PASS', 'K5b': 'PASS', 'production_seal': False, 'ship_approval': False, 'VK2_done': False}
with locked(bus / 'RESULTS.jsonl'):
    prior = [json.loads(s) for s in (bus / 'RESULTS.jsonl').read_text().splitlines() if s.strip()]
    if not any(r.get('job') == record['job'] and r.get('metric') == record['metric'] for r in prior):
        with (bus / 'RESULTS.jsonl').open('a') as f:
            f.write(json.dumps(record) + chr(10))
state = root / 'outputs/release/v27-s3/STATE.md'
line = f"""
{stamp}: VK2 source f616445c materialized with verified G1d dossier (13 stages, 1959 source files). Context context-v278 has 2531 pinned files and exact checked weights. Staging build completed in {image['elapsed_seconds']:.3f}s from the CUDA runtime base. Image {image['image_id']}.
K5/K5b were each re-run independently on fresh empty result mounts: PASS, 3/3 private IDs and actual untouched train ToolEnv hashes. This is preseal safety-net evidence: the entrypoint rejects the qualification manifest. It is not sealed production/runtime or tar approval. Exact-source P50/P30/notebook jobs remain pending; seal then rebuild metadata and repeat K1-K5/K5b with independent checker before VK2 DONE/C4.
Completed B22 rehearsal image was reclaimed with tombstone; context and weights retained. Docker returned space asynchronously; current free space {shutil.disk_usage(root).free/2**30:.2f}GiB. Never delete protected archives. Current serialized S2-pre qualification queue is work/v27/s2-launch-queue-v278.log.
"""
with state.open('a') as f:
    f.write(line)
learn = root / 'research/lifemate/v27-LEARN.md'
with learn.open('a') as f:
    f.write('- G1d dossier21:28: reused unchanged C source scanner and exact controller453ae9f1 review to resolve one train/spec-overlap lexical file; retained raw FAIL, verified1959 source hashes and13-stage model/resource bindings with negative attachment tests. Only the clean checked attachment ships; no raw quarantine or obsolete draft indexes.\n')
    f.write('- S3 preseal21:38: existing B22 build and official Docker cache-prune documentation reused. Corrected-source staging image builds before remote parity completes; a qualification manifest intentionally fails production entry, so early K5/K5b only prove the shell fallback and split priority. Gate: repeat exact no-argument tests on the final sealed image before VK2 DONE. Cache-only prune reclaimed0B; authorized completed B22 image removal returned space asynchronously; protected images and all archives retained.\n')
print(json.dumps({'time': stamp, 'preseal_contract': 'GO', 'VK2_done': False, 'free_gib': shutil.disk_usage(root).free/2**30}))
