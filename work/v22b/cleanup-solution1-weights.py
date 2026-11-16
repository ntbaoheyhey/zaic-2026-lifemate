"""Remove only B7's downloaded model copy after the exact archive is verified."""
import datetime
import json
import shutil
import sys
from pathlib import Path

sys.path[:0] = ['.worktrees/ship/scripts', '.worktrees/ship/src']
from lifemate.run_io import atomic_json
from v20_g1_evaluate import sha, verify_files

root = Path('outputs/release/v22-solution1')
load = lambda p: json.loads(Path(p).read_text())
archive = load(root/'archive-receipt.json')
done = load('outputs/handoff/v22/B7.done')
release = load(root/'context/release.json')
assert archive['status'] == 'VERIFIED' and archive['gzip_test'] == archive['docker_load'] == 'PASS'
assert done['archive']['sha256'] == archive['sha256']
assert sha(Path(archive['archive'])) == archive['sha256']
assert sha(root/'context/release.json') == archive['release_sha256']
assert not (root/'weights-cleanup.json').exists()
weights = root/'context/package/models'
before = shutil.disk_usage(root).free/2**30
records = []
for component in ('llm', 'asr'):
    directory = weights/component
    verify_files(directory, release['models'][component]['files_sha256'])
    records.append({
        'path': str(directory),
        'bytes': sum(p.stat().st_size for p in directory.rglob('*') if p.is_file()),
        'files_sha256': release['models'][component]['files_sha256'],
        'recover': 'Load the verified archive and docker cp /code/package/models/'+component+' from its image.',
        'archive': archive['archive'], 'archive_sha256': archive['sha256'],
        'image_id': archive['image_id'],
        'authorization': 'codex-v22-B section B7.2: delete downloaded weights after verifying the tar; retain submitted tar.',
    })
lock = Path('outputs/handoff/disk-cleanup.lockdir')
lock.mkdir()
try:
    assert not Path('outputs/handoff/mac-model.lockdir').exists()
    for record in records:
        directory = Path(record['path'])
        atomic_json(directory.with_name(directory.name+'.DELETED.json'), record)
        shutil.rmtree(directory)
finally:
    lock.rmdir()
result = {'time': datetime.datetime.now().astimezone().isoformat(), 'before_gib': before,
          'after_gib': shutil.disk_usage(root).free/2**30, 'removed': records,
          'archive_retained': True, 'current_image_retained': True, 'other_projects_untouched': True}
atomic_json(root/'weights-cleanup.json', result)
print(json.dumps({k:v for k,v in result.items() if k != 'removed'}), flush=True)
