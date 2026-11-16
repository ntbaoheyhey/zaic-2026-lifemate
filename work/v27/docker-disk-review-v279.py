"""Retain read-only Docker inventory for exact scoped cleanup planning."""
import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[2]
now = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
out = repo / 'work/v27' / ('docker-disk-review-' + now.strftime('%Y%m%dT%H%M%S'))
out.mkdir()
commands = {
    'system-df': ['docker', 'system', 'df', '--format', 'json'],
    'images': ['docker', 'image', 'ls', '--digests', '--no-trunc', '--format', 'json'],
    'containers': ['docker', 'ps', '-a', '--no-trunc', '--format', 'json'],
    'build-cache': ['docker', 'buildx', 'du', '--format', 'json'],
}
for name, command in commands.items():
    result = subprocess.run(command, cwd=repo, capture_output=True, text=True, timeout=60)
    (out / (name + '.stdout')).write_text(result.stdout)
    (out / (name + '.stderr')).write_text(result.stderr)
    assert result.returncode == 0, name
rows = [json.loads(line) for line in (out / 'system-df.stdout').read_text().splitlines()]
report = {'time': now.isoformat(), 'status': 'READ_ONLY_INVENTORY_NO_CLEANUP',
    'free_gib': shutil.disk_usage(repo).free / 2**30, 'docker_summary': rows,
    'removed_images': [], 'removed_files': [], 'bytes_reclaimed': 0,
    'note': 'Reported reclaimable bytes may include protected/shared layers; no amount is authorized or claimed as reclaimed.'}
(out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({'receipt': str((out / 'receipt.json').relative_to(repo)), 'free_gib': report['free_gib'],
    'status': report['status']}))
print((out / 'images.stdout').read_text())
print((out / 'containers.stdout').read_text())
