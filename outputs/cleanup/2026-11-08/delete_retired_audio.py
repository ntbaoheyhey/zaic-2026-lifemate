"""Optional future action, ONLY after the user independently confirms retirement."""
import argparse
import hashlib
import json
import pathlib
import subprocess
import time

parser = argparse.ArgumentParser()
parser.add_argument('--confirmed-retired', required=True)
args = parser.parse_args()
root = pathlib.Path(__file__).resolve().parents[3]
out = pathlib.Path(__file__).resolve().parent
prefix = args.confirmed_retired.rstrip('/') + '/'
assert prefix.startswith('outputs/kaggle/') and '..' not in prefix
rows = [x for x in json.loads((out / 'audio-duplicates.json').read_text()) if x['path'].startswith(prefix)]
assert rows
active = (out / 'active.txt').read_text().splitlines()
assert not any(args.confirmed_retired == x or args.confirmed_retired.startswith(x + '/') for x in active)
assert not (root / 'outputs/handoff/mac-model.lockdir').exists()
check = subprocess.run(['lsof', '+D', str(root / args.confirmed_retired)], capture_output=True)
assert check.returncode == 1 and not check.stdout
for row in rows:
    target = root / row['path']
    source = pathlib.Path(row['source'])
    if not target.exists():
        continue
    assert target.is_file() and not target.is_symlink()
    assert time.time() - target.stat().st_mtime > 7200
    assert hashlib.sha256(target.read_bytes()).hexdigest() == row['sha256']
    assert hashlib.sha256(source.read_bytes()).hexdigest() == row['sha256']
    with (out / 'future-manual-actions.jsonl').open('a') as handle:
        handle.write(json.dumps(dict(row, deleted_at=time.time())) + '\n')
    target.unlink()
print('Removed only SHA-verified duplicate WAVs; original kit and all metadata retained.')
