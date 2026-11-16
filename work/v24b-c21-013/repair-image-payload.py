"""Copy one omitted, already-qualified file without changing the sealed source."""

import json
import shutil
import subprocess
from pathlib import Path

from kaggle_common import atomic_json, load, now, sha

root = Path('outputs/release/v24-solution1-c21-013')
repair = root / 'image-payload-repair'
plan = load(repair / 'plan.json')
old = load(repair / 'attempt1/image-receipt.json')
assert not (root / 'image-receipt.json').exists()
assert shutil.disk_usage(root).free / 2**30 >= 95
assert sha(root / 'context/release.json') == plan['release_sha256'] == old['release_sha256']
assert sha(root / 'context/Dockerfile') == plan['pinned_dockerfile_sha256']
assert sha(repair / 'build-context/pinned-Dockerfile') == plan['pinned_dockerfile_sha256']
assert sha(repair / 'build-context/Dockerfile') == plan['build_recipe_sha256']
assert load(root / 'parity.json')['status'] == 'PASS'
base = json.loads(subprocess.check_output(['docker', 'image', 'inspect', plan['base_image_tag']], text=True))[0]
assert base['Id'] == plan['base_image_id'] == old['image_id']
command = ['docker', 'build', '--network', 'none', '--platform', 'linux/amd64',
           '--tag', plan['image_tag'], str(repair / 'build-context')]
with (repair / 'build.log').open('x') as log:
    subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
image = json.loads(subprocess.check_output(['docker', 'image', 'inspect', plan['image_tag']], text=True))[0]
assert image['Architecture'] == 'amd64' and image['Os'] == 'linux'
assert image['RootFS']['Layers'][:-1] == base['RootFS']['Layers']
assert len(image['RootFS']['Layers']) == len(base['RootFS']['Layers']) + 1
for key in ['Env', 'Cmd', 'Entrypoint', 'WorkingDir', 'Labels', 'ExposedPorts']:
    assert image['Config'].get(key) == base['Config'].get(key), key
probe = '''import hashlib,json,pathlib
r=pathlib.Path('/code');release=json.loads((r/'release.json').read_text());bad=[];total=0
def check(path,expected,label):
 global total
 total+=1
 if not path.is_file():bad.append({'path':label,'actual':None});return
 with path.open('rb') as f:actual=hashlib.file_digest(f,'sha256').hexdigest()
 if actual!=expected:bad.append({'path':label,'actual':actual,'expected':expected})
for n,h in release['source_sha256'].items():check(r/n,h,n)
models={}
for name,m in release['models'].items():
 for n,h in m['files_sha256'].items():check(r/'package/models'/name/n,h,'package/models/'+name+'/'+n)
 models[name]=len(m['files_sha256'])
print(json.dumps({'status':'PASS' if not bad else 'FAIL','source_files':len(release['source_sha256']),
 'model_files':models,'total_files':total,'mismatches':bad,
 'release_sha256':hashlib.sha256((r/'release.json').read_bytes()).hexdigest()}))
'''
run = subprocess.run(['docker', 'run', '--rm', '--network', 'none', '--platform',
                      'linux/amd64', image['Id'], 'python', '-c', probe],
                     text=True, capture_output=True, check=True, timeout=180)
checked = json.loads(run.stdout)
checked.update(time=now().isoformat(), image_id=image['Id'], network='none', model_inference=False)
atomic_json(repair / 'image-payload-validation.json', checked)
assert checked['status'] == 'PASS' and not checked['mismatches']
assert checked['source_files'] == 1613
assert checked['release_sha256'] == plan['release_sha256']
assert sha(root / 'context/release.json') == plan['release_sha256']
record = {'time': now().isoformat(), 'image_tag': plan['image_tag'],
          'image_id': image['Id'], 'image_bytes': image['Size'], 'platform': 'linux/amd64',
          'runtime_image_id': old['runtime_image_id'], 'release_sha256': plan['release_sha256'],
          'dockerfile_sha256': plan['pinned_dockerfile_sha256'],
          'build_recipe_sha256': plan['build_recipe_sha256'],
          'log': str(repair / 'build.log'), 'log_sha256': sha(repair / 'build.log'),
          'free_after_gib': shutil.disk_usage(root).free / 2**30,
          'payload_repair': {'base_image_id': base['Id'], 'new_layers': 1,
                             'change': 'Exact already-qualified Dockerfile added at /code/Dockerfile',
                             'validation': str(repair / 'image-payload-validation.json'),
                             'validation_sha256': sha(repair / 'image-payload-validation.json'),
                             'source_manifest_and_weights_unchanged': True}}
atomic_json(root / 'image-receipt.json', record)
print(json.dumps(record), flush=True)
