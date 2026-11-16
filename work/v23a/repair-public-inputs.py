"""Remove Finder metadata from unstarted public inputs without changing inference."""
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tarfile
import tempfile

sys.path.insert(0, 'scripts')
from v208_prepare_public import seal
from v208_public_worker import stage_public_input

sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
load = lambda p: json.loads(Path(p).read_text())
claims = load('outputs/handoff/kaggle-claims.json')['claims']
for jobid in sys.argv[1:]:
    assert not any(c['job'] == jobid for c in claims)
    assert not (Path('outputs/kaggle') / jobid / 'launch/push-attempt.json').exists()
    job = Path('kaggle/jobs') / jobid
    plan = load(job / 'plan.local.json')
    original = copy.deepcopy(plan)
    source = job / 'public-input'
    manifest = load(source / 'manifest.json')
    assert sha(source / 'manifest.json') == plan['input_manifest_sha256']
    removed = [name for name in manifest['files_sha256'] if Path(name).name == '.DS_Store']
    if not removed:
        print(json.dumps({'job': jobid, 'status': 'already_clean'}))
        continue
    assert sha(job / 'input/public-input.tar.gz') == plan['input_archive_sha256']
    for name, pin in manifest['files_sha256'].items():
        assert sha(source / name) == pin
    for name in removed:
        (source / name).unlink()
        del manifest['files_sha256'][name]
    (source / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    temporary = Path(tempfile.mkdtemp(prefix=jobid + '-input-', dir='work/v23a'))
    try:
        (temporary / 'input').mkdir()
        archive = temporary / 'input/public-input.tar.gz'
        with tarfile.open(archive, 'w:gz') as stream:
            for path in sorted(source.rglob('*')):
                if path.is_file() and '__pycache__' not in path.parts:
                    stream.add(path, arcname=path.relative_to(source).as_posix(), recursive=False)
        plan.update(input_archive_sha256=sha(archive), input_manifest_sha256=sha(source / 'manifest.json'))
        for key in plan:
            if key not in {'input_archive_sha256', 'input_manifest_sha256'}:
                assert plan[key] == original[key]
        worker = (job / 'input/public-worker.py').read_bytes()
        report = seal(plan, worker, temporary)
        # Exercise Kaggle's expanded layout, the exact failure mode from attempt 1.
        stage_public_input(source, temporary / 'verified-expanded', plan)
        prior = load(job / 'cpu-preflight.json')
        extra = {key: value for key, value in prior.items() if key not in report}
        extra['expanded_input_verified'] = True
        extra['removed_finder_metadata'] = removed
        (temporary / 'cpu-preflight.json').write_text(json.dumps({**report, **extra}, indent=2) + '\n')
        for name in ['input/public-input.tar.gz', 'input/public-plan.zlib', 'input/public-worker.py', 'kernel/notebook.ipynb', 'plan.local.json', 'preflight.json', 'cpu-preflight.json']:
            os.replace(temporary / name, job / name)
    finally:
        shutil.rmtree(temporary)
    print(json.dumps({'job': jobid, 'removed_finder_files': len(removed), 'expanded_input_verified': True, 'inference_unchanged': True}), flush=True)
