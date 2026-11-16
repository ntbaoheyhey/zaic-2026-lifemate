"""Stage the exact W4b export and every selected parent for source-only review."""
import base64
import hashlib
import json
import shutil
import sys
import zlib
from common import ROOT, HERE, job, load, sha, write, now
from dossier_contract import PRIOR, TRAIN, export, stages_for, export_resources
from v22_release_reproduction import validate, instructions


def prepare(key):
    remote, plan, source, payload, release, pins = export(key)
    stages, parents = stages_for(key, plan)
    out = HERE / 'dossiers' / key / 'prepared'
    assert not out.exists() and shutil.disk_usage(ROOT).free >= 80 * 2**30
    out.mkdir(parents=True)
    shutil.copytree(PRIOR / 'stages', out / 'stages')
    shutil.copytree(PRIOR / 'receipts', out / 'receipts')
    for stage in stages:
        for name, pin in stage['source_files_sha256'].items():
            assert sha(out / 'stages' / stage['id'] / name) == pin
    for parent in parents:
        for name, pin in parent['metadata_sha256'].items():
            dest = out / 'receipts/v26a-g1d-final-01' / parent['checkpoint'] / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(TRAIN / 'collected' / parent['prefix'] / name, dest)
            assert sha(dest) == pin
    baseline = ROOT / '.worktrees/ship/kaggle/jobs/v23b-f5-c1646-wpm-all-public-01/input/p0-plan.zlib'
    assert sha(baseline) == payload['baseline_plan_sha256']
    baseline_files = json.loads(zlib.decompress(baseline.read_bytes()))['files']
    name = job(key, 'merge'); source_files = {}
    for filename, pin in {**source['source_sha256'], 'release.json': sha(remote / 'source/release.json')}.items():
        raw = payload['release'].encode() if filename == 'release.json' else payload['overrides'][filename].encode() if filename in payload['overrides'] else base64.b64decode(baseline_files[filename.removeprefix('package/')], validate=True)
        assert hashlib.sha256(raw).hexdigest() == pin and raw == (remote / 'source' / filename).read_bytes()
        mapped = 'Dockerfile.txt' if filename == 'Dockerfile' else filename
        target = out / 'stages' / name / mapped
        target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(raw)
        source_files[mapped] = pin
    for filename in ('notebook.ipynb', 'plan.local.json'):
        target = out / 'stages' / name / filename
        shutil.copy2(remote / filename, target); source_files[filename] = sha(target)
    terminal = load(remote / 'collected/terminal.json')
    for filename, pin in terminal['files_sha256'].items():
        if filename == 'install.log':
            continue
        target = out / 'receipts' / name / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(remote / 'collected' / filename, target); assert sha(target) == pin
    shutil.copy2(remote / 'collected/terminal.json', out / 'receipts' / name / 'terminal.json')
    shutil.copy2(HERE / 'dossier-resources' / (key + '.json'), out / 'receipts' / name / 'remote-resources.json')
    stages.append({'id': name, 'component': 'llm', 'depends_on': ['v26a-g1d-final-01', 'v23b-wpl-all-export-02'],
                  'seed': 2026, 'description': 'Recorded alpha1 uniform merged-weight soup of retained G1d checkpoints ' + ','.join(str(p['count']) for p in parents) + '; unchanged WPL all5036 epoch4.',
                  'source_files_sha256': source_files, 'source_commit': source['source_commit'],
                  'output_files_sha256': {'release/package/models/' + model + '/' + filename: pin for model, record in release['models'].items() for filename, pin in record['files_sha256'].items()},
                  'resources': export_resources(key, plan, payload, parents), 'environment': {},
                  'commands': [['python', '-m', 'jupyter', 'nbconvert', '--to', 'notebook', '--execute', 'notebook.ipynb']],
                  'original_notebook_sha256': sha(remote / 'notebook.ipynb'), 'original_plan_sha256': sha(remote / 'plan.local.json'),
                  'provenance_receipt': 'receipts/' + name + '/merge-result.json', 'source_availability': 'included_and_byte_verified'})
    descriptor = {'format': 'v22-training-reproduction', 'training_data_policy': 'train-only', 'stages': stages,
                  'inference_files_sha256': {m: r['files_sha256'] for m, r in release['models'].items()},
                  'complete_attachable': False, 'source_origin_review_required': True, 'training_rerun': False,
                  'status': 'W4B_EXACT_SOURCE_PENDING_SEPARATE_CONTENT_ATTACHMENT_CHECK', 'export_evidence': pins}
    validate(descriptor, release)
    write(out / 'reproduction.json', descriptor)
    (out / 'README.md').write_text(instructions(descriptor))
    write(out / 'manifest.json', {'time': now().isoformat(), 'files_sha256': {str(p.relative_to(out)): sha(p) for p in sorted(out.rglob('*')) if p.is_file()}})
    print(json.dumps({'candidate': key, 'stages': len(stages), 'parents': [p['count'] for p in parents], 'source_only': True, 'complete_attachable': False}))


if __name__ == '__main__':
    prepare(sys.argv[1])
