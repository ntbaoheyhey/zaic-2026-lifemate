import ast
import csv
import datetime
import json
from pathlib import Path
import shlex

root = Path.cwd()
out = root / 'outputs/cleanup/2026-11-07/deep-01'
plan = json.loads((out / 'plan.json').read_text())
corrections = {}
for row in plan:
    if row.get('remote_restore'):
        command = '~/.kaggle-venv/bin/python outputs/cleanup/2026-11-07/deep-01/restore_kaggle.py ' + shlex.quote(row['path'] + '.DELETED.json')
        corrections[row['path']] = command
        row['restore'] = command
        row['evidence']['reproducible'] = command
        side = root / (row['path'] + '.DELETED.json')
        if side.exists():
            data = json.loads(side.read_text())
            data['restore'] = command
            data['evidence']['reproducible'] = command
            data['restore_helper'] = 'outputs/cleanup/2026-11-07/deep-01/restore_kaggle.py'
            side.write_text(json.dumps(data, indent=2) + '\n')
(out / 'plan.json').write_text(json.dumps(plan, indent=2) + '\n')
with (out / 'plan.tsv').open('w') as handle:
    writer = csv.writer(handle, delimiter='\t')
    writer.writerow(['path', 'bytes', 'group', 'what', 'decision', 'reason', 'evidence', 'restore'])
    for row in plan:
        writer.writerow([row['path'], row['bytes'], row['group'], row['what'], row['decision'], row['reason'], json.dumps(row['evidence'], ensure_ascii=False), row['restore']])
github = {item['path']: item for item in json.loads((out / 'github-actions.json').read_text()) if item['action'] in ['WORKTREE_REMOVE', 'BRANCH_DELETE']}
for directory in [out.parent, out]:
    path = directory / 'tombstones.jsonl'
    original = path.read_text()
    rows = [json.loads(line) for line in original.splitlines()]
    for row in rows:
        if row['path'] in corrections and row.get('run') == 'deep-01':
            row['restore'] = corrections[row['path']]
            row['evidence']['reproducible'] = corrections[row['path']]
    path.write_text(''.join(json.dumps(row) + '\n' for row in rows))
    path = directory / 'actions.tsv'
    with path.open() as handle:
        reader = csv.DictReader(handle, delimiter='\t')
        columns = reader.fieldnames
        rows = list(reader)
    for name in ['branch', 'head']:
        if name not in columns:
            columns.append(name)
    for row in rows:
        if row['path'] in corrections:
            row['restore'] = corrections[row['path']]
        if row['path'] in github and row['action'] == github[row['path']]['action']:
            source = github[row['path']]
            row['branch'] = source.get('branch', source['path'])
            row['head'] = source['head']
    with path.open('w') as handle:
        writer = csv.DictWriter(handle, columns, delimiter='\t')
        writer.writeheader()
        writer.writerows(rows)
path = out / 'file-actions.json'
rows = json.loads(path.read_text())
for row in rows:
    if row['path'] in corrections:
        row['restore'] = corrections[row['path']]
path.write_text(json.dumps(rows, indent=2) + '\n')
for filename in ['restore_kaggle.py', 'apply_cleanup.py']:
    ast.parse((out / filename).read_text())
lock = root / 'outputs/handoff/disk-cleanup.json'
data = json.loads(lock.read_text())
data.update(status='verifying', payload_deletions=78, updated_at=datetime.datetime.now().astimezone().isoformat())
temp = lock.with_suffix('.json.tmp')
temp.write_text(json.dumps(data, indent=2) + '\n')
temp.replace(lock)
(out / 'restore-command-correction.json').write_text(json.dumps({'reason': 'Use account-specific SDK helper for both datasets and kernels; the original dataset restore command incorrectly used kernels output.', 'paths': list(corrections), 'time': datetime.datetime.now().astimezone().isoformat()}, indent=2) + '\n')
print('Corrected and validated recovery receipts:', len(corrections))
