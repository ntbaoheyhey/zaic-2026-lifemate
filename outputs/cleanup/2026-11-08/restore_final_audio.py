import hashlib
import json
import pathlib
import shutil

root = pathlib.Path(__file__).resolve().parents[3]
out = pathlib.Path(__file__).resolve().parent
rows = json.loads((out / 'final-actions-plan.json').read_text())
for row in rows:
    if row['kind'] != 'duplicate-audio':
        continue
    for entry in row['files']:
        source = pathlib.Path(entry['source'])
        assert hashlib.sha256(source.read_bytes()).hexdigest() == entry['sha256']
        dest = root / entry['path']
        if dest.exists():
            assert hashlib.sha256(dest.read_bytes()).hexdigest() == entry['sha256']
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, dest)
print('Restored all SHA-verified retired L2 audio copies.')
