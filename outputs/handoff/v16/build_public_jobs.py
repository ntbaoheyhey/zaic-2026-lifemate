"""Prepare exact-S1 public shards; a passing A152 gate is required at launch."""
import argparse
import hashlib
import json
import os
import shutil
import sys
import tarfile
import tempfile
from pathlib import Path

sys.path[:0] = ['scripts', 'src']
from kaggle_public_shards import prepare_shard
from submission_entrypoint import verify_package

sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
release = Path('outputs/release/pipeline-03')
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('gate', type=Path, nargs='?')
parser.add_argument('--prepare-only', action='store_true')
parser.add_argument('--parent', type=Path, default=Path('outputs/kaggle/v16-s1-pipeline03-a152-02'))
args = parser.parse_args()
gate_path = args.gate
if not args.prepare_only:
    assert gate_path is not None
    gate = json.loads(gate_path.read_text())
    assert gate['passed'] is True and gate['samples'] == 152
    assert abs(gate['score'] - 30.55764411027569) <= 1
    assert gate['timeouts'] <= 3 and gate['execution_errors'] == 0
    assert gate['package_sha256'] == sha(release / 'package/package.json')
    assert gate['entrypoint_sha256'] == sha(release / 'cuda_release_entrypoint.py')
verify_package(release / 'package')
base = args.parent if args.prepare_only else gate_path.parent.parent
assert base.name.startswith('v16-s1-pipeline03-a152-')
parent = json.loads((base / 'preflight.json').read_text())
assert parent['four_layout_preflight'] and parent['dataset_reused']
root = Path(os.environ['LIFEMATE_DATA_ROOT'])
for index in range(2):
    jobid = f'v16-s2-pipeline03-public-p{index}-01'
    job = Path('outputs/kaggle') / jobid
    job.mkdir(exist_ok=False)
    payload = job / 'payload'
    payload.mkdir()
    (job / 'upload').mkdir()
    (job / 'kernel').mkdir()
    for p in release.rglob('*'):
        if not p.is_file() or p.suffix == '.safetensors' or '__pycache__' in p.parts:
            continue
        rel = p.relative_to(release)
        if rel.parts[0] not in {'package', 'release.json', 'cuda_release_entrypoint.py', 'runtime-requirements.txt'}:
            continue
        dest = payload / 'release' / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dest)
    selection = prepare_shard(root, payload / 'public-input', index)
    assert selection['samples'] == 317
    (job / 'selection.json').write_text(json.dumps(selection, indent=2) + '\n')
    with tarfile.open(job / 'upload/bundle.tar.gz', 'w:gz') as tar:
        tar.add(payload, arcname='payload')
    nb = json.loads((base / 'kernel/notebook.ipynb').read_text())
    code = ''.join(nb['cells'][0]['source'])
    code = code.replace(json.loads((base / 'preflight.json').read_text())['archive_sha256'], sha(job / 'upload/bundle.tar.gz'))
    code = code.replace(base.name, jobid).replace("data=stage/'payload/dev-a-input'", "data=stage/'payload/public-input'")
    assert code.count('dev-a-input/bundle.json') == 1
    code = code.replace('dev-a-input/bundle.json', 'public-input/public_test/public_test.jsonl')
    code = code.replace(parent['panel_sha256'], selection['dataset_sha256'])
    needle = "'--input',str(data/'data'),'--dev-a-bundle',str(data),"
    assert code.count(needle) == 1
    code = code.replace(needle, "'--input',str(data),'--split','public_test',")
    code = code.replace("'samples':152", "'samples':317")
    compile(code, 'notebook', 'exec')
    # Exercise the exact input resolver, including Kaggle's extracted mount.
    setup = code[code.index('def prepare_release('):code.index("stage=Path('/kaggle/temp/")]
    namespace = dict(Path=Path, sha=sha, tarfile=tarfile, shutil=shutil)
    exec(setup, namespace)
    layouts = []
    with tempfile.TemporaryDirectory(dir='outputs/handoff/v16') as tmp:
        temporary = Path(tmp)
        for compressed in (True, False):
            for nested in (False, True):
                name = f'archive-{compressed}-nested-{nested}'
                mount = temporary / name / 'input'
                target = mount / ('datasets/owner/source/versions/1' if nested else 'source')
                target.mkdir(parents=True)
                if compressed:
                    (target / 'bundle.tar.gz').symlink_to((job / 'upload/bundle.tar.gz').resolve())
                else:
                    shutil.copytree(payload, target / 'payload')
                staged = namespace['prepare_release'](mount, temporary / name / 'stage')
                assert sha(staged / 'public-input/public_test/public_test.jsonl') == selection['dataset_sha256']
                layouts.append(name)
    nb['cells'][0]['source'] = code.splitlines(True)
    (job / 'kernel/notebook.ipynb').write_text(json.dumps(nb, indent=2) + '\n')
    km = json.loads((base / 'kernel/kernel-metadata.json').read_text())
    km.update(id='<KAGGLE_OWNER>/notebook-zaic26-' + jobid, title='[Notebook]ZAIC26_' + jobid, dataset_sources=['<KAGGLE_OWNER>/lifemate-' + jobid])
    (job / 'kernel/kernel-metadata.json').write_text(json.dumps(km, indent=2) + '\n')
    receipt = {'job': jobid, 'samples': 317, 'index': index, 'count': 2, 'package_sha256': sha(release / 'package/package.json'), 'entrypoint_sha256': sha(release / 'cuda_release_entrypoint.py'), 'gate_sha256': sha(gate_path) if gate_path else None, 'gate_required_at_launch': True, 'gate_parent': str(base), 'archive_sha256': sha(job / 'upload/bundle.tar.gz'), 'notebook_sha256': sha(job / 'kernel/notebook.ipynb'), 'selection': selection, 'four_layout_preflight': layouts, 'labels_uploaded': False, 'gold_transcripts_uploaded': False}
    (job / 'preflight.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps({'prepared': jobid, 'samples': 317, 'package_sha256': receipt['package_sha256']}))
