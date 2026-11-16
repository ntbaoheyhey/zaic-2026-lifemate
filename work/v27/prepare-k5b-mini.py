"""Add a distinct train-derived public-shaped decoy to the private fixture."""
import copy
import hashlib
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path
root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / '.worktrees/ship/src'))
from lifemate.asr import audio_references
train = Path.home() / 'Downloads/train+public_test/train'
prior = root / 'work/v27/k5-private-mini'
dest = root / 'work/v27/k5-private-public-mini'
assert not dest.exists()
receipt = json.loads((prior / 'fixture.json').read_text())
assert hashlib.sha256((train / 'train.jsonl').read_bytes()).hexdigest() == receipt['train_manifest_sha256']
shutil.copytree(prior, dest, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
folder = dest / 'public_test'
folder.mkdir()
shutil.copytree(train / 'zaic_tools', folder / 'zaic_tools', ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
shutil.copy2(train / 'train_tools_catalog.json', folder / 'public_test_tools_catalog.json')
environment = folder / 'public_test_environment'
environment.mkdir()
rows = [json.loads(line) for line in (train / 'train.jsonl').read_text().splitlines() if line.strip()][3:6]
visible = []
for row in rows:
    sid = row['id']
    source = train / 'train_environment' / sid
    if source.is_dir():
        shutil.copytree(source, environment / sid)
    else:
        source = train / 'train_environment' / (sid + '.json')
        assert source.is_file()
        shutil.copy2(source, environment / source.name)
    item = {k: copy.deepcopy(row[k]) for k in ('id', 'context', 'history', 'audio') if k in row}
    for turn in item.get('history', []):
        if turn.get('role') == 'user':
            turn.pop('text', None)
            turn.pop('audio_text', None)
    for name in audio_references(item):
        source = (train / name).resolve()
        assert source.is_relative_to(train) and source.is_file()
        target = folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    visible.append(item)
public_ids = {r['id'] for r in visible}
private_rows = [json.loads(s) for s in (dest / 'private_test/private_test.jsonl').read_text().splitlines()]
assert len(public_ids) == 3 and not public_ids.intersection(r['id'] for r in private_rows)
(folder / 'public_test.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False) + chr(10) for r in visible))
result = {'time': datetime.now().astimezone().isoformat(), 'source_split': 'train',
    'private_samples': 3, 'public_decoy_samples': 3, 'disjoint_ids': True,
    'train_manifest_sha256': receipt['train_manifest_sha256'], 'public_or_private_data_read': False,
    'files_sha256': {str(p.relative_to(dest)): hashlib.sha256(p.read_bytes()).hexdigest()
                     for p in dest.rglob('*') if p.is_file() and p.name != 'fixture.json'}}
(dest / 'fixture.json').write_text(json.dumps(result, indent=2) + chr(10))
print(json.dumps({k: v for k, v in result.items() if k != 'files_sha256'}))
