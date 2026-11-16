"""Reclaim completed B2 staging payloads; preserve source receipts and code."""
import datetime
import hashlib
import json
import shutil
import subprocess
import time
from pathlib import Path

root = Path.cwd().resolve()
bus = root / 'outputs/handoff/v22'
staging = root / '.worktrees/ship/kaggle/jobs'
recovery = json.loads((root / 'work/v22b/disk-recovery-check/recovery.json').read_text())
assert recovery['source_read_verified'] and recovery['verified_private']
assert (bus / 'B2.done').exists()
claims = json.loads((root / 'outputs/handoff/kaggle-claims.json').read_text())['claims']
jobs = ('v22b-asr-qx-01', 'v22b-asr-whisper-large-01', 'v22b-asr-whisper-small-01')
sha = lambda p: hashlib.file_digest(p.open('rb'), 'sha256').hexdigest()
records = []
for name in jobs:
    matches = [c for c in claims if c['job'] == name]
    assert all(c.get('session') == 'V22B' and c['status'] == 'done' for c in matches)
    if not matches:
        assert name == 'v22b-asr-qx-01'
        assert not (root / 'outputs/kaggle' / name / 'launch/push-attempt.json').exists()
    for subdir in ('bundle', 'input'):
        folder = staging / name / subdir
        files = [p for p in folder.rglob('*') if p.is_file() and not p.is_symlink()
                 and (p.suffix in {'.wav', '.safetensors'} or p.name.endswith('.tar.gz'))]
        if not files:
            continue
        details = []
        for path in files:
            assert path.resolve().is_relative_to(staging.resolve())
            stat = path.stat()
            assert time.time() - stat.st_mtime > 7200
            digest = sha(path)
            if path.suffix == '.safetensors':
                assert stat.st_nlink > 1
                assert digest == sha(root / 'models/v7-b-asr2-fp16-01/model.safetensors')
            details.append({'path': str(path.relative_to(root)), 'bytes': stat.st_size,
                            'sha256': digest, 'mtime_ns': stat.st_mtime_ns,
                            'links_before': stat.st_nlink})
        records.append({'path': str(folder.relative_to(root)), 'files': details,
                        'bytes': sum(row['bytes'] for row in details),
                        'recovery': recovery,
                        'reason': 'Completed or superseded B2 staging. Original train kit, canonical ASR2, source manifests, code, and private Kaggle training input remain available.'})

before = shutil.disk_usage(root).free / 1024**3
stamp = datetime.datetime.now().astimezone().isoformat()
audit = {'time': stamp, 'free_before_gib': before, 'items': records, 'applied': False}
audit_path = bus / 'disk-cleanup-B-staging.json'
assert not audit_path.exists(), 'Never repeat an applied cleanup receipt'
audit_path.write_text(json.dumps(audit, indent=2) + '\n')
table = [f'\n## B {stamp}', f'Free before: {before:.3f} GiB; target 110 GiB; floor 60 GiB.',
         '', '| Path | Logical GiB | Verdict | Reason |', '|---|---:|---|---|']
for row in records:
    table.append(f"| {row['path']} | {row['bytes'] / 1024**3:.3f} | delete payload only | {row['reason']} |")
table.extend([
    '| Protected ASR2/base models, a035 package, pipeline-03 | 14.303 | keep | Required recovery and safety package. |',
    '| outputs/kaggle/v21-* and v22*; handoff/v20 and v22 | retained | keep | Protected measurements, model provenance and handoff. |',
    '| Main checkout kaggle/jobs and work/v20 | retained | keep | Session A owns these paths. |',
    '| Active B3 staging | 0.199 | keep | Running paired measurement; recent and required for collection. |',
    '| Docker lifemate-runtime:v21-a035 and v21-qwen3-2507 | shared layers | keep | Current safety runtime and required packaging parent. |',
    '| Docker build cache | 14.579 | keep | Mostly shared current-runtime layers; no worthwhile uniquely attributable obsolete cache. |',
    '', 'Detailed project sizes: work/v22b/disk-project-kib.txt; Docker inventory and cache inspection: work/v22b/docker-*-audit.txt.',
    'All selected payloads are older than two hours. The private training dataset and exact source receipt were read from acc18 immediately before this cleanup. Local source metadata and scripts remain. No model tensors are downloaded.',
])
with (bus / 'DISK.md').open('a') as handle:
    handle.write('\n'.join(table) + '\n')

lock = root / 'outputs/handoff/disk-cleanup.lockdir'
lock.mkdir()
try:
    for row in records:
        tombstone = root / (row['path'] + '.DELETED.json')
        assert not tombstone.exists()
        for file in row['files']:
            path = root / file['path']
            stat = path.stat()
            assert stat.st_size == file['bytes'] and stat.st_mtime_ns == file['mtime_ns']
            assert time.time() - stat.st_mtime > 7200
        tombstone.write_text(json.dumps({'time': stamp, **row}, indent=2) + '\n')
        for file in row['files']:
            (root / file['path']).unlink()
    audit.update(applied=True, free_after_gib=shutil.disk_usage(root).free / 1024**3)
    audit_path.write_text(json.dumps(audit, indent=2) + '\n')
    after = audit['free_after_gib']
    with (bus / 'DISK.md').open('a') as handle:
        handle.write(f'\nApplied {sum(r["bytes"] for r in records) / 1024**3:.3f} GiB logical payload removal. Free after: {after:.3f} GiB; shortfall to 110 GiB: {max(0, 110-after):.3f} GiB. Hardlinked data remains at the protected original source; logical removal is not physical space reclaimed.\n')
finally:
    lock.rmdir()
print(json.dumps({'free_before_gib': before, 'free_after_gib': audit['free_after_gib'],
                  'logical_removed_gib': sum(r['bytes'] for r in records)/1024**3,
                  'shortfall_to_110_gib': max(0, 110-audit['free_after_gib']),
                  'payload_files': sum(len(r['files']) for r in records)}))
