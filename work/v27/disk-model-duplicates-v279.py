"""Inventory manifest-declared model copies without changing any model file."""
import hashlib
import json
import shutil
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[2]
now = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
dest = repo / 'work/v27' / ('model-copy-inventory-' + now.strftime('%Y%m%dT%H%M%S'))
dest.mkdir()
groups = defaultdict(dict)
manifests = []
for manifest in sorted((repo / 'outputs/release').rglob('release.json')):
    if manifest.is_symlink():
        continue
    release = json.loads(manifest.read_text())
    models = release.get('models', {})
    if not isinstance(models, dict):
        continue
    entries = []
    for role, model in models.items():
        if not isinstance(model, dict):
            continue
        for name, pin in model.get('files_sha256', {}).items():
            path = manifest.parent / 'package/models' / role / name
            if not path.is_file() or path.is_symlink():
                continue
            assert path.resolve().is_relative_to(repo / 'outputs/release')
            stat = path.stat()
            if stat.st_size < 100_000_000:
                continue
            record = {'path': str(path.relative_to(repo)), 'bytes': stat.st_size,
                      'allocated_bytes': stat.st_blocks * 512,
                      'device': stat.st_dev, 'inode': stat.st_ino,
                      'nlink': stat.st_nlink, 'mtime_ns': stat.st_mtime_ns}
            groups[(pin, stat.st_size)][str(path)] = record
            entries.append(record['path'])
    if entries:
        manifests.append({'path': str(manifest.relative_to(repo)),
                          'sha256': hashlib.sha256(manifest.read_bytes()).hexdigest(),
                          'status': release.get('status'), 'model_files': entries})
rows = []
for (pin, size), paths in groups.items():
    copies = list(paths.values())
    inodes = {(row['device'], row['inode']) for row in copies}
    rows.append({'declared_sha256': pin, 'bytes': size, 'distinct_inodes': len(inodes),
                 'known_paths': len(copies), 'paths': copies,
                 'logical_duplicate_bytes': size * (len(inodes) - 1)})
report = {'time': now.isoformat(), 'status': 'READ_ONLY_MODEL_COPY_INVENTORY',
          'free_gib': shutil.disk_usage(repo).free / 2**30, 'manifests': manifests,
          'groups': rows, 'model_bytes_read': False, 'bytes_reclaimed': 0,
          'mutated_model_files': False, 'cleanup_authorized': False,
          'note': 'Manifest pins are not fresh hashes. Distinct inodes can be APFS clones; logical duplicates do not prove reclaimable physical blocks.'}
(dest / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({'receipt': str((dest / 'receipt.json').relative_to(repo)),
                  'manifest_count': len(manifests), 'groups': len(rows),
                  'duplicate_groups': [{k: v for k, v in row.items() if k != 'paths'}
                                       for row in rows if row['distinct_inodes'] > 1],
                  'free_gib': report['free_gib']}))
