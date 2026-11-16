"""Build only the verified sealed package and retain exact image provenance."""
import datetime
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path[:0] = ['scripts', 'src']
from lifemate.run_io import atomic_json
from v20_g1_evaluate import sha, verify_files

assert datetime.datetime.now().astimezone() >= datetime.datetime.fromisoformat('2026-11-14T18:00:00+07:00'), 'S1 packaging starts18:00 VN'
assert datetime.datetime.now().astimezone() < datetime.datetime.fromisoformat('2026-11-16T18:00:00+07:00'), 'No rebuild after Monday18:00'

root = Path('outputs/release/v24-solution1-c21-013').resolve()
context = root/'context'
release = json.loads((context/'release.json').read_text())
assert release['status'] == 'sealed'
parity = json.loads((root/'parity.json').read_text())
assert parity['status'] == 'PASS' and parity['source_commit'] == release['source_commit']
assert release['qualification']['p50_identical'] == 634
verify_files(context, release['source_sha256'])
assert not (root/'image-receipt.json').exists(), 'Use the already built image'
assert shutil.disk_usage(root).free/1024**3 >= 95
runtime = 'lifemate-runtime:v21-qwen3-2507'
base = json.loads(subprocess.check_output(['docker','image','inspect',runtime],text=True))[0]
assert base['Id'] == 'sha256:57026284cce1d65140fb02e8bbf617a11bfd592c7031fc90244e9768f0ffca64'
assert base['Architecture'] == 'amd64' and base['Os'] == 'linux'
tag = 'lifemate:v24-s1-c21-013-f5c1646-wplall-e4'
command = ['docker','build','--platform','linux/amd64','--label','lifemate.release=v24-solution1','--build-arg','RUNTIME_IMAGE='+runtime,'--tag',tag,str(context)]
if '--record-built' not in sys.argv:
    with (root/'build.log').open('x') as log:
        subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,check=True)
image = json.loads(subprocess.check_output(['docker','image','inspect',tag],text=True))[0]
if '--record-built' in sys.argv:
    build_log = (root/'build.log').read_text()
    assert image['Id'].split(':', 1)[1] in build_log
    assert 'naming to docker.io/library/'+tag+' done' in build_log
    assert '#16 DONE' in build_log
assert image['Architecture'] == 'amd64' and image['Os'] == 'linux'
assert image['Config'].get('Entrypoint') in ([],None)
assert image['Config']['Cmd'] == ['bash','/code/predict.sh']
assert image['Config']['Labels']['lifemate.release'] == 'v24-solution1'
result = {'time':datetime.datetime.now().astimezone().isoformat(), 'image_tag':tag,
          'image_id':image['Id'], 'image_bytes':image['Size'], 'platform':'linux/amd64',
          'runtime_image_id':base['Id'], 'release_sha256':sha(context/'release.json'),
          'dockerfile_sha256':sha(context/'Dockerfile'), 'log_sha256':sha(root/'build.log'),
          'free_after_gib':shutil.disk_usage(root).free/1024**3}
atomic_json(root/'image-receipt.json',result)
print(json.dumps(result),flush=True)
