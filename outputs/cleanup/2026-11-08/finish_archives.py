import csv
import datetime
import hashlib
import json
import os
import pathlib
import subprocess
import time

root = pathlib.Path.cwd()
out = root / 'outputs/cleanup/2026-11-08'
assert (root / 'outputs/handoff/disk-cleanup.lockdir').is_dir()
assert not (root / 'outputs/handoff/mac-model.lockdir').exists()
active = (out / 'active.txt').read_text().splitlines()
active_files = json.loads((out / 'active-before.json').read_text())
excluded = (out / 'protected-account-paths.txt').read_text().splitlines()
stamp = lambda: datetime.datetime.now().astimezone().isoformat()
def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(2**20), b''):
            h.update(block)
    return h.hexdigest()
def free():
    stat = os.statvfs('/System/Volumes/Data')
    return stat.f_bavail * stat.f_frsize

rows = []
proofs = json.loads((out / 'archive-proof-level9.json').read_text())
for item in proofs:
    assert item['fully_restorable']
    restore = 'python3 outputs/cleanup/2026-11-07/deep-01/restore_archive.py ' + item['restore_spec']
    check = subprocess.run(restore.split() + ['--verify-only'], capture_output=True, text=True)
    (out / ('final-restore-' + pathlib.Path(item['path']).parts[2] + '.log')).write_text(check.stdout + check.stderr)
    assert check.returncode == 0
    reason = 'Terminal COMPLETE and collected public confirmation job; exact retained-source archive reconstruction verified.'
    if 'v16-l2-' in item['path']:
        reason = 'Unlaunched L2 A152 staging: V16-FINDINGS entries V16-L2-AUDIO-PREFLIGHT-01 and V16-FULL-CHECKS-02 say unlaunched; kernel owner remains placeholder; BOARD closes L2 without A152. Exact retained-source archive reconstruction verified.'
    rows.append({'path': item['path'], 'bytes': item['bytes'], 'group': 'B', 'kind': 'archive', 'files': [{k: item[k] for k in ['path', 'bytes', 'sha256']}], 'reason': reason, 'restore': restore, 'evidence': {'origin': 'Local Kaggle staging archive', 'usage': reason, 'reproducible': item['restore_spec'], 'copies': 'All members retained at SHA-pinned paths; exact compressed SHA-256 verified', 'impact': 'Only retired staging requires reconstruction'}})
prefix = 'outputs/kaggle/v16-l2-visible-grounding-a152-01'
audio = [x for x in json.loads((out / 'audio-duplicates.json').read_text()) if x['path'].startswith(prefix + '/')]
assert len(audio) == 534
rows.append({'path': prefix + '/payload/dev-a-input/data/train/audio', 'bytes': sum(x['bytes'] for x in audio), 'group': 'E', 'kind': 'duplicate-audio', 'files': audio, 'reason': 'Unlaunched L2 A152 branch is closed; WAVs are exact copies of protected competition originals. Archive restore specification now uses originals directly.', 'restore': 'python3 outputs/cleanup/2026-11-08/restore_final_audio.py', 'evidence': {'origin': 'Local L2 payload audio', 'usage': 'Never launched; closed L2 BOARD and V16-FINDINGS', 'reproducible': 'Every source SHA-256 reverified', 'copies': 'Protected train+public_test originals', 'impact': 'Only retired staging needs recopy'}})
paths = [f['path'] for row in rows for f in row['files']]
ignored = subprocess.run(['git', 'check-ignore', '--stdin', '-z'], input='\0'.join(paths) + '\0', capture_output=True, text=True)
assert set(ignored.stdout.rstrip('\0').split('\0')) == set(paths)
for job in {str((root / p).parents[1]) for p in [x['path'] for x in proofs]}:
    opened = subprocess.run(['lsof', '+D', job], capture_output=True, text=True)
    assert opened.returncode == 1 and not opened.stdout, opened.stdout
for row in rows:
    for entry in row['files']:
        rel = entry['path']
        path = root / rel
        assert path.is_file() and not path.is_symlink()
        assert rel not in active_files
        assert not any(rel == p or rel.startswith(p + '/') for p in active + excluded)
        assert time.time() - path.stat().st_mtime > 7200
        assert path.stat().st_size == entry['bytes'] and digest(path) == entry['sha256']
        if entry.get('source'):
            assert digest(pathlib.Path(entry['source'])) == entry['sha256']
(out / 'final-actions-plan.json').write_text(json.dumps(rows, indent=2) + '\n')
for row in rows:
    assert not (root / 'outputs/handoff/mac-model.lockdir').exists()
    row['deleted_at'] = stamp()
    side = root / (row['path'] + '.DELETED.json')
    assert subprocess.run(['git', 'check-ignore', '-q', str(side)]).returncode == 0
    side.write_text(json.dumps(row, indent=2) + '\n')
    with (out / 'tombstones.jsonl').open('a') as handle:
        handle.write(json.dumps(row) + '\n'); handle.flush(); os.fsync(handle.fileno())
    before = free()
    for entry in row['files']:
        (root / entry['path']).unlink()
    with (out / 'actions.tsv').open('a') as handle:
        csv.writer(handle, delimiter='\t').writerow([stamp(), row['group'], row['path'], len(row['files']), row['bytes'], free() - before, 'deleted'])
    print('Deleted', row['path'], row['bytes'], flush=True)
with (out / 'plan.tsv').open('a') as handle:
    writer = csv.writer(handle, delimiter='\t')
    for row in rows:
        writer.writerow([row['path'], row['bytes'], row['group'], row['kind'], 'XOÁ', row['reason'], json.dumps(row['evidence']), row['restore']])
decisions = [x for x in json.loads((out / 'user-decisions.json').read_text()) if x['path'] != prefix]
(out / 'user-decisions.json').write_text(json.dumps(decisions, indent=2) + '\n')
with (out / 'user-decisions.tsv').open('w') as handle:
    writer = csv.DictWriter(handle, fieldnames=['path', 'bytes', 'reason', 'command'], delimiter='\t'); writer.writeheader(); writer.writerows(decisions)
