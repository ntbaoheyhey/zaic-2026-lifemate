"""Stage exact local publication bytes after read-only owner verification."""
import datetime
import hashlib
import json
import shutil
from pathlib import Path

from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest

root = Path('outputs/v13-eng/t048-launch-02')
cpu = Path('outputs/v13-eng/t048-cpu-02')
job = Path('outputs/kaggle/v13-eng-t048-generated-01')
old = Path('outputs/kaggle/v13-eng-t042-exports-01')
account = json.loads((root / 'selected-account.json').read_text())['account']
directory = Path(json.loads(Path('kaggle/accounts.local.json').read_text())[account]).expanduser()
with KaggleClient(api_token=(directory / 'access_token').read_text().strip()) as client:
    request = IntrospectTokenRequest()
    request.token = client.api_token
    identity = client.security.oauth_client.introspect_token(request)
    assert identity.active and identity.username
    owner = identity.username

assert not job.exists()
job.mkdir()
shutil.copytree(cpu / 'payload', job / 'payload', ignore=shutil.ignore_patterns('__pycache__'))
(job / 'dataset').mkdir()
(job / 'kernel').mkdir()
shutil.copyfile(cpu / 'dataset/bundle.tar.gz', job / 'dataset/bundle.tar.gz')
shutil.copyfile(cpu / 'notebook.ipynb', job / 'kernel/notebook.ipynb')
dataset = json.loads((old / 'dataset/dataset-metadata.json').read_text())
dataset['title'] = 'lifemate-' + job.name
dataset['id'] = owner + '/' + dataset['title']
kernel = json.loads((old / 'kernel/kernel-metadata.json').read_text())
kernel['title'] = 'notebook-zaic26-' + job.name
kernel['id'] = owner + '/' + kernel['title']
kernel['dataset_sources'] = [dataset['id']]
assert kernel['is_private'] is True
for path, value in [(job / 'dataset/dataset-metadata.json', dataset),
                    (job / 'kernel/kernel-metadata.json', kernel)]:
    path.write_text(json.dumps(value, indent=2) + '\n')

sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
freeze = json.loads((cpu / 'freeze.json').read_text())
assert sha(job / 'payload/manifest.json') == freeze['manifest_sha256']
assert sha(job / 'kernel/notebook.ipynb') == freeze['notebook_sha256']
assert sha(job / 'dataset/bundle.tar.gz') == freeze['archive_sha256']
receipt = {
    'time': datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
    'account': account, 'authenticated_owner': owner, 'private': True,
    'notebook': kernel['id'], 'dataset': dataset['id'],
    'manifest_sha256': freeze['manifest_sha256'],
    'notebook_sha256': freeze['notebook_sha256'],
    'archive_sha256': freeze['archive_sha256'],
    'remote_mutation': False,
}
with (root / 'staging.json').open('x') as stream:
    stream.write(json.dumps(receipt, indent=2) + '\n')
print(json.dumps({key: receipt[key] for key in ('account', 'private', 'remote_mutation')}))
