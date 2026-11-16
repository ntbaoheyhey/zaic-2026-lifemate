"""Remove the explicitly abandoned LifeMate Docker builds, preserving other projects."""
import datetime
import json
import os
import re
import subprocess
from pathlib import Path

ROOT = Path.cwd()
OUT = ROOT / 'outputs/cleanup/2026-11-09-deep'
assert (ROOT / 'outputs/handoff/disk-cleanup.lockdir').is_dir()
assert not (ROOT / 'outputs/handoff/mac-model.lockdir').exists()

def run(args):
    result = subprocess.run(args, capture_output=True, text=True)
    with (OUT / 'docker-actions.log').open('a') as log:
        log.write(json.dumps(args) + '\n' + result.stdout + result.stderr + '\n')
    if result.returncode:
        raise RuntimeError(f'{args[0:3]} returned {result.returncode}; see docker-actions.log')
    return result.stdout

def record(row):
    row['deleted_at'] = datetime.datetime.now().astimezone().isoformat()
    with (OUT / 'tombstones.jsonl').open('a') as f:
        f.write(json.dumps(row) + '\n')
        f.flush()
        os.fsync(f.fileno())

before = json.loads((OUT / 'docker-image-inspect-before.json').read_text())
tags = ['lifemate:pipeline-03-v16-cleanup', 'lifemate:pipeline-03-main-mmr', 'lifemate-runtime:v7-c-py313-02']
images = [next(x for x in before if tag in (x.get('RepoTags') or [])) for tag in tags]
for tag, expected in zip(tags, images):
    current = json.loads(run(['docker', 'image', 'inspect', tag]))[0]
    assert current['Id'] == expected['Id']

# Keep the exact source and frozen dependency manifests, without another copy of weights.
sources = [(tags[0], 'lifemate-v16-cpu-production-04'), (tags[1], None)]
for tag, container in sources:
    temporary = container is None
    if temporary:
        container = run(['docker', 'create', '--name', 'lifemate-cleanup-source-20261109', tag]).strip()
    dest = OUT / ('source-' + tag.split(':', 1)[1])
    dest.mkdir(exist_ok=True)
    (dest / 'package').mkdir(exist_ok=True)
    for name in ['release.json', 'cuda_release_entrypoint.py']:
        run(['docker', 'cp', f'{container}:/opt/lifemate/{name}', str(dest / name)])
    for name in ['src', 'scripts', 'configs', 'data', 'training', 'README.md', 'pyproject.toml', 'package.json', 'Dockerfile', '.dockerignore']:
        run(['docker', 'cp', f'{container}:/opt/lifemate/package/{name}', str(dest / 'package' / name)])
    if temporary:
        run(['docker', 'rm', container])

for name in ['lifemate-v16-cpu-production-04', 'lifemate-v16-s1-cpu-01']:
    c = json.loads(run(['docker', 'inspect', name]))[0]
    assert c['State']['Status'] == 'exited'
    assert all(x['Type'] == 'bind' for x in c['Mounts'])
    record({'path': 'docker-container:' + name, 'id': c['Id'], 'reason': 'User retired the obsolete LifeMate pipeline; stopped diagnostic container.', 'restore': 'Recreate from docker-container-inspect.json; historical logs and diff retained.'})
    run(['docker', 'rm', name])

for tag, item in zip(tags, images):
    record({'path': 'docker-image:' + tag, 'id': item['Id'], 'bytes_including_shared_layers': item['Size'], 'reason': 'User explicitly confirmed this pipeline is abandoned and is not the official submission pipeline.', 'restore': 'Rebuild runtime from outputs/release/v7-c-runtime313-build-02/Dockerfile and pinned gate-constraints.txt. Rebuild a retired pipeline from its retained exact source snapshot and canonical weights. A rebuild is not promised to reproduce the historical image ID; the old ID/config/layers remain in docker-image-inspect-before.json.'})
    run(['docker', 'image', 'rm', tag])

# Prune only independently identified LifeMate cache records, leaves before parents.
plan = json.loads((OUT / 'docker-cache-delete-plan.json').read_text())
remaining = {x['id']: x for x in plan}
while remaining:
    parents = {p for x in remaining.values() for p in re.findall(r'^ - (\S+)', x['text'], re.M)}
    leaves = [key for key in remaining if key not in parents]
    assert leaves
    for key in leaves:
        row = remaining.pop(key)
        record({'path': 'docker-build-cache:' + key, 'metadata': row['text'], 'reason': 'Cache belongs to abandoned LifeMate CUDA/runtime/package build; other project cache IDs excluded.', 'restore': 'Rebuild from retained Dockerfiles and dependency pins when the final winning package is ready.'})
        run(['docker', 'buildx', 'prune', '--all', '--force', '--filter', 'id=' + key])

after = json.loads(run(['docker', 'image', 'inspect', *[x['Id'] for x in before if x not in images]]))
assert {x['Id'] for x in after} == {x['Id'] for x in before if x not in images}
(OUT / 'docker-unrelated-images-after.json').write_text(json.dumps(after, indent=2) + '\n')
(OUT / 'docker-df-after.txt').write_text(run(['docker', 'system', 'df', '-v']))
(OUT / 'docker-buildx-after.txt').write_text(run(['docker', 'buildx', 'du', '--verbose']))
print('Removed 3 abandoned LifeMate images, 2 exited containers and 24 scoped cache records. Other images preserved.', flush=True)
