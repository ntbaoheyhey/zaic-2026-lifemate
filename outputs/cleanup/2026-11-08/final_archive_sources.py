import gzip
import json
import pathlib

root = pathlib.Path.cwd()
out = root / 'outputs/cleanup/2026-11-08'
duplicates = {x['path']: x for x in json.loads((out / 'audio-duplicates.json').read_text())}
for row in json.loads((out / 'archive-proof-level9.json').read_text()):
    path = root / row['restore_spec']
    spec = json.loads(gzip.open(path, 'rt').read())
    changed = 0
    for part in spec['parts']:
        if part.get('path') in duplicates:
            original = duplicates[part['path']]
            assert original['sha256'] == part['sha256']
            part['path'] = original['source']
            changed += 1
    with gzip.open(path, 'wt') as handle:
        json.dump(spec, handle, separators=(',', ':'))
    print(row['path'], 'canonical source substitutions', changed)
print('L2 sample', next(x for x in duplicates.values() if 'v16-l2-visible-grounding-a152-01/' in x['path']))
