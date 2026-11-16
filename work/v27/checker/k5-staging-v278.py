"""Re-run both preseal S3 output-path tests with fresh result mounts."""
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
root = Path(__file__).resolve().parents[3]
out = root / 'outputs/release/v27-s3/staging-build-v278'
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
source = load(root / 'outputs/release/v27-s3/context-v278/release.json')
assert source['status'] == 'qualification'
image = json.loads(subprocess.check_output(['docker', 'image', 'inspect', 'lifemate:v27-s3-vk2-staging-not-for-submission']))[0]
assert image['Id'] == load(out / 'image.json')['image_id']
assert image['Config'].get('Entrypoint') in (None, []) and image['Config']['Cmd'] == ['bash', '/code/predict.sh']
tool = root / 'research/lifemate/tools/check_portal_run.py'
assert sha(tool) == source['source_sha256']['package/scripts/check_portal_run.py']
checks = {}
for label, fixture in [('K5', 'k5-private-mini'), ('K5b', 'k5-private-public-mini')]:
    data = root / 'work/v27' / fixture
    report = out / (label + '-preseal-checker.json')
    assert not report.exists()
    subprocess.run([sys.executable, '-I', str(tool), image['Id'], str(data),
        str(out / (label.lower() + '-preseal-checker-result')), '--timeout', '600', '--json', str(report)], check=True)
    record = load(report)
    assert record['verdict'] == 'PASS' and record['selected_split'] == 'private_test'
    assert record['input'] == record['lines'] == 3
    output = Path(record['result_dir']) / 'submission.jsonl'
    rows = [json.loads(s) for s in output.read_text().splitlines()]
    sys.path.insert(0, str(data / 'private_test'))
    from zaic_tools import ToolEnv
    for row in rows:
        env = ToolEnv('private_test', row['id'], root=data)
        assert row['tool_calls'] == [] and row['time'] == 0
        assert row['state_hash'] == env.get_state_hash()
    if label == 'K5b':
        decoys = {json.loads(s)['id'] for s in (data / 'public_test/public_test.jsonl').read_text().splitlines()}
        assert not decoys.intersection(row['id'] for row in rows)
    checks[label] = {'verdict': 'PASS', 'report_sha256': sha(report), 'prediction_sha256': sha(output),
                     'actual_untouched_ToolEnv_hashes_verified': 3}
report = {'time': datetime.now().astimezone().isoformat(), 'verdict': 'GO',
    'scope': 'Preseal no-argument shell safety net only. Entrypoint rejects the qualification manifest, then real ToolEnv fallbacks repair all rows. Repeat both checks on the sealed production image.',
    'image_id': image['Id'], 'source_commit': source['source_commit'], 'checks': checks,
    'producer_metrics_read': False, 'separate_checker': True, 'final_image_approved': False,
    'VK2_done': False, 'archive_md5': None}
target = root / 'outputs/handoff/v22/C/v27C-S3-preseal-output-contract.json'
assert not target.exists()
target.write_text(json.dumps(report, indent=2) + chr(10))
print(json.dumps(report))
