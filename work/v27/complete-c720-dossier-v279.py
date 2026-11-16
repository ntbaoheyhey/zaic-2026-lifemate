"""Add the exact c720 export to the independently checked training ancestry."""
import ast
import base64
import copy
import json
import shutil
import sys
import zlib
from datetime import datetime
from zoneinfo import ZoneInfo

from c720_export_contract_v279 import BASE, BUS, JOB, REMOTE, ROOT, evidence, load, sha
from v22_release_reproduction import instructions, validate

sys.path[:0] = [str(ROOT / p) for p in ('scripts', 'src', 'outputs/handoff/v22/A/g1/operations-source-v1', 'outputs/kaggle/group-sharing-20261105-01')]
from share_records import metadata
from v25_collect import authenticate

prior = BASE / 'training-dossier-v279'
out = BASE / 'dossier-complete-v279'
assert not out.exists()
review = load(BUS / 'C/v27C-c720-training-dossier-v279.json')
assert review['verdict'] == 'GO' and review['separate_checker']
assert sha(prior / 'draft.json') == review['draft_sha256'] and sha(prior / 'manifest.json') == review['manifest_sha256']
for name, pin in load(prior / 'manifest.json')['files_sha256'].items():
    assert sha(prior / name) == pin
release, terminal, export_pins = evidence()
plan = load(REMOTE / 'plan.local.json')
source = load(REMOTE / 'source/release.json')
nb = load(REMOTE / 'notebook.ipynb')
tree = ast.parse(''.join(nb['cells'][0]['source']))
assignments = {n.targets[0].id: n.value for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)}
payload = json.loads(zlib.decompress(base64.b64decode(ast.literal_eval(assignments['payload'].args[0].args[0].args[0]), validate=True)))
assert ast.literal_eval(assignments['plan']) == plan
baseline = ROOT / '.worktrees/ship/kaggle/jobs/v23b-f5-c1646-wpm-all-public-01/input/p0-plan.zlib'
assert sha(baseline) == payload['baseline_plan_sha256']
baseline_files = json.loads(zlib.decompress(baseline.read_bytes()))['files']
api = authenticate(ROOT, 'acc4')
with api.build_kaggle_client() as client:
    kernel = metadata(client, {'kind': 'kernels', 'ref': terminal['kernel_slug']})
    assert kernel['isPrivate'] and kernel['currentVersionNumber'] == 1
    resources_meta = []
    for kind, key in [('datasets', 'datasetDataSources'), ('kernels', 'kernelDataSources')]:
        for ref in kernel[key]:
            detail = metadata(client, {'kind': kind, 'ref': ref})
            assert detail['isPrivate'] and detail['currentVersionNumber'] == 1
            if kind == 'datasets':
                assert [v['versionNumber'] for v in detail['versions']] == [1]
            resources_meta.append({'kind': kind, 'ref': ref, 'metadata': detail})
shutil.copytree(prior, out)
def put(name, value):
    path = out / name
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = value if isinstance(value, bytes) else (json.dumps(value, indent=2) + '\n').encode()
    path.write_bytes(raw)
    return sha(path)
put('receipts/' + JOB + '/remote-resources.json', {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
    'observing_account': 'acc4', 'kernel': kernel, 'resources': resources_meta, 'B_files_written': False})
source_files = {}
for name, pin in {**source['source_sha256'], 'release.json': sha(REMOTE / 'source/release.json')}.items():
    if name == 'release.json':
        raw = payload['release'].encode()
    else:
        raw = payload['overrides'][name].encode() if name in payload['overrides'] else base64.b64decode(baseline_files[name.removeprefix('package/')], validate=True)
    assert __import__('hashlib').sha256(raw).hexdigest() == pin
    assert raw == (REMOTE / 'source' / name).read_bytes()
    mapped = 'Dockerfile.txt' if name == 'Dockerfile' else name
    source_files[mapped] = put('stages/' + JOB + '/' + mapped, raw)
for name in ('notebook.ipynb', 'plan.local.json'):
    source_files[name] = put('stages/' + JOB + '/' + name, (REMOTE / name).read_bytes())
for name, pin in terminal['files_sha256'].items():
    assert sha(REMOTE / 'collected' / name) == pin
    if name != 'install.log':
        put('receipts/' + JOB + '/' + name, (REMOTE / 'collected' / name).read_bytes())
put('receipts/' + JOB + '/terminal.json', (REMOTE / 'collected/terminal.json').read_bytes())
resources = []
for item in resources_meta:
    kind, ref = item['kind'], item['ref']
    if kind == 'datasets':
        pins = plan['asr']['files_sha256'] if 'wpl-all-inference' in ref else {payload['baseline_plan_name']: payload['baseline_plan_sha256']}
    else:
        assert ref.endswith('v26a-g1d-final-01')
        prefix = 'fit/checkpoints/c00000720/'
        pins = {prefix + 'adapter/' + name: pin for name, pin in plan['spec']['adapter_sha256'].items()}
        pins[prefix + 'training.json'] = plan['spec']['checkpoint_record_sha256']
        pins[prefix + 'input-provenance.json'] = plan['spec']['training_provenance_sha256']
        for name, pin in pins.items():
            assert sha(ROOT / 'outputs/kaggle/v26a-g1d-final-01/collected' / name) == pin
    resources.append({'url': 'https://www.kaggle.com/' + ('datasets/' if kind == 'datasets' else 'code/') + ref + ('/versions/1' if kind == 'datasets' else ''),
        'revision': '1', 'files_sha256': pins,
        'instructions': 'Mount the original private resource version1 and verify every selected file hash. This is the retained c720 inference export.'})
resources.append({'url': 'https://huggingface.co/' + plan['model']['base_model'] + '/tree/' + plan['model']['base_revision'],
    'revision': plan['model']['base_revision'], 'files_sha256': plan['spec']['base_sha256'],
    'instructions': 'Download the exact upstream FP16 base revision before the recorded alpha1 merge.'})
stages = copy.deepcopy(load(prior / 'draft.json')['stages'])
stages.append({'id': JOB, 'component': 'llm', 'depends_on': ['v26a-g1d-final-01', 'v23b-wpl-all-export-02'],
    'seed': 2026, 'description': 'Recorded alpha1 inference export of retained G1d c720 and unchanged WPL all5036 epoch4.',
    'source_files_sha256': source_files, 'source_commit': source['source_commit'],
    'output_files_sha256': {'release/package/models/' + model + '/' + name: pin for model, record in release['models'].items() for name, pin in record['files_sha256'].items()},
    'resources': resources, 'environment': {}, 'commands': [['python', '-m', 'jupyter', 'nbconvert', '--to', 'notebook', '--execute', 'notebook.ipynb']],
    'original_notebook_sha256': sha(REMOTE / 'notebook.ipynb'), 'original_plan_sha256': sha(REMOTE / 'plan.local.json'),
    'provenance_receipt': 'receipts/' + JOB + '/merge-result.json', 'source_availability': 'included_and_byte_verified'})
descriptor = {'format': 'v22-training-reproduction', 'training_data_policy': 'train-only', 'stages': stages,
    'inference_files_sha256': {model: record['files_sha256'] for model, record in release['models'].items()},
    'complete_attachable': False, 'status': 'EXACT_C720_DESCRIPTOR_PENDING_INDEPENDENT_CONTENT_AND_ATTACHMENT_REVIEW',
    'source_origin_review_required': True, 'training_rerun': False, 'export_evidence': export_pins}
validate(descriptor, release)
put('reproduction.json', descriptor)
put('README.md', instructions(descriptor).encode())
put('manifest.json', {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
    'files_sha256': {str(p.relative_to(out)): sha(p) for p in sorted(out.rglob('*')) if p.is_file() and p.name != 'manifest.json'}})
print(json.dumps({'status': descriptor['status'], 'stages': len(stages), 'export_source_files': len(source_files), 'complete_attachable': False}))
