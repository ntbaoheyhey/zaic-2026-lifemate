"""Read-only relationship summary for a prospective scoped S1 cleanup."""
import json
from pathlib import Path

here = Path(__file__).resolve().parent
rows = [json.loads(s) for s in (here/'swap-all-cache-1715.jsonl').read_text().splitlines()]
root = 'fyfa2uk1vqoljmnqhgsth4st9'
targets = {root}
while True:
    children = {r['ID'] for r in rows if targets.intersection(r.get('Parents') or [])}
    if children <= targets:
        break
    targets |= children
print(json.dumps({'cache_descendants': [r for r in rows if r['ID'] in targets]}, indent=2))
images = json.loads((here/'swap-cleanup-images-1709.json').read_text())
for r in images:
    print(json.dumps({'image': r['Id'], 'tags': r['RepoTags'], 'layers': r['RootFS']['Layers']}))
