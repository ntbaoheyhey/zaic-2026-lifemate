"""Probe the no-argument shell safety net on the unsealed S3 staging image."""
import json
import subprocess
import sys
from pathlib import Path
root = Path(__file__).resolve().parents[2]
out = root / 'outputs/release/v27-s3/staging-build-v278'
image = json.loads((out / 'image.json').read_text())
assert not image['sealed'] and not image['uploadable']
for label, fixture in [('K5', 'k5-private-mini'), ('K5b', 'k5-private-public-mini')]:
    report = out / (label + '-preseal.json')
    assert not report.exists()
    command = [sys.executable, '-I', str(root / 'research/lifemate/tools/check_portal_run.py'),
        image['image_id'], str(root / 'work/v27' / fixture), str(out / (label.lower() + '-preseal-result')),
        '--timeout', '600', '--json', str(report)]
    result = subprocess.run(command, check=False)
    assert result.returncode == 0
    record = json.loads(report.read_text())
    assert record['verdict'] == 'PASS' and record['input'] == record['lines'] == 3
    log = Path(record['container_log']).read_text()
    assert 'Release does not have the required sealed or qualification state' in log
    print(json.dumps({'check': label, 'status': 'PRESEAL_SHELL_FALLBACK_PASS',
        'image_id': image['image_id'], 'sealed': False, 'final_image_K5_still_required': True}), flush=True)
