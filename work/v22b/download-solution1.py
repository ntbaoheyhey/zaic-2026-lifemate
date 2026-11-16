"""Download only the qualified inference tensors; reuse the verified source bytes."""
import datetime
import concurrent.futures
import json
import os
import re
import shutil
import sys
from pathlib import Path

sys.path[:0] = ['.worktrees/ship/scripts', '.worktrees/ship/src']
from v20_g1_evaluate import sha, verify_files
from lifemate.run_io import atomic_json

job = 'v22b-release-cuda20-s1-01'
load = lambda p: json.loads(Path(p).read_text())
claim = next(c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job'] == job)
assert claim['session'] == 'V22B' and claim['status'] == 'done'
collected = Path('outputs/kaggle') / job / 'collected'
receipt, parity = load(collected/'collection.json'), load(collected/'parity.json')
assert receipt['remote_status'] == 'COMPLETE' and parity['status'] == 'PASS'
assert parity['samples'] == 20 and parity['offline_socket_guard']
root = Path('outputs/release/v22-solution1')
root.mkdir(parents=True, exist_ok=True)
assert not (root/'context').exists(), 'Retain the existing downloaded context'
free_before = shutil.disk_usage(root).free / 1024**3
assert free_before >= 95
folder = Path(load('kaggle/accounts.local.json')[claim['account']]).expanduser()
os.environ['KAGGLE_CONFIG_DIR'] = str(folder)
os.environ['KAGGLE_API_TOKEN'] = (folder/'access_token').read_text().strip()
from kaggle.api.kaggle_api_extended import KaggleApi
api = KaggleApi()
api.authenticate()
assert str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1] == 'COMPLETE'
stage = root/'download'
source = Path('.worktrees/ship/kaggle/jobs')/job/'assets/release'
if not (stage/'release').exists():
    shutil.copytree(source, stage/'release', ignore=shutil.ignore_patterns('release.json'))
files = []
cursor = None
while True:
    downloaded, cursor = api.kernels_output(
        claim['kernel_slug']+'/1', str(stage),
        file_pattern=r'^release/release[.]json$',
        force=False, quiet=True, page_token=cursor, page_size=100,
    )
    files.extend(downloaded)
    if not cursor:
        break
context = stage/'release'
assert sha(context/'release.json') == parity['release_sha256']
release = load(context/'release.json')
assert release['status'] == 'qualification'
selection = load('outputs/handoff/v22/A2B.json')['solution1_llm']
assert release['checkpoint_spec_sha256'] == selection['spec_sha256']
verify_files(context, release['source_sha256'])
reused = []
pending = []
for component in ('llm','asr'):
    for name, expected in release['models'][component]['files_sha256'].items():
        target = context/'package/models'/component/name
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and sha(target) == expected:
            continue
        source_local = Path('models/v7-b-asr2-fp16-01')/name
        if component == 'asr' and source_local.is_file() and sha(source_local) == expected:
            # Reuse only the exact protected ASR2 bytes; do not modify the source.
            temporary = target.with_name(target.name+'.verified-copy')
            shutil.copyfile(source_local, temporary)
            assert sha(temporary) == expected
            temporary.replace(target)
            marker = target.with_name(target.name+'.kaggle-partial')
            if marker.exists(): marker.unlink()
            reused.append(component+'/'+name)
        else:
            pending.append((component,name,expected))
print(json.dumps({'local_verified_reuse':len(reused),'pending_download_files':len(pending)}),flush=True)
def fetch(item):
    component,name,expected = item
    client = KaggleApi()
    client.authenticate()
    cursor = None
    paths = []
    while True:
        downloaded,cursor = client.kernels_output(claim['kernel_slug']+'/1',str(stage),
            file_pattern='^'+re.escape('release/package/models/'+component+'/'+name)+'$',
            force=False,quiet=True,page_token=cursor,page_size=100)
        paths.extend(downloaded)
        if not cursor: break
    assert sha(context/'package/models'/component/name) == expected
    print(json.dumps({'verified':component+'/'+name}),flush=True)
    return paths
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    for result in pool.map(fetch,pending): files.extend(result)
for component in ('llm', 'asr'):
    verify_files(context/'package/models'/component, release['models'][component]['files_sha256'])
os.rename(context, root/'context')
result = {
    'time': datetime.datetime.now().astimezone().isoformat(),
    'job': job, 'notebook_version': 1, 'status': 'VERIFIED',
    'release_sha256': parity['release_sha256'],
    'free_before_gib': free_before, 'free_after_gib': shutil.disk_usage(root).free/1024**3,
    'downloaded_files': len(files),
    'local_verified_files_reused': reused,
    'weights_bytes': sum(p.stat().st_size for p in (root/'context/package/models').rglob('*') if p.is_file()),
    'source_reused_from_qualified_assets': True,
}
atomic_json(root/'download-receipt.json', result)
print(json.dumps(result), flush=True)
