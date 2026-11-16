"""Independently test future S3 full-config operations without approving S3."""
import copy
import hashlib
import importlib.util
import io
import json
import subprocess
import sys
import tarfile
import tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from archive_config_v279 import bound_config, verify_loaded_config

repo = Path(__file__).resolve().parents[3]
here = Path(__file__).parent
bus = repo / 'outputs/handoff/v22/C'
sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
load = lambda path: json.loads(path.read_text())
prepared_path = repo / 'work/v27/s3-archive-schema-prepared-v279.json'
prepared = load(prepared_path)
for group in ('originals_sha256', 'outputs_sha256'):
    assert all(sha(here / name) == pin for name, pin in prepared[group].items())


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


extractor = module('future_extractor', repo / 'work/v27/extract-s3-archive-config-v279.py')
content = module('future_content', here / 's3-content-v279r.py')
raw = load(bus / 'v27C-S2-tar-independent-raw.json')
prior = load(bus / 'analysis-public/v27C-S1b-tar-independent-raw.json')
config_path = repo / 'work/v27/archive-config-v279/S2-config.json'
prior_path = repo / 'work/v27/archive-config-v279/S1b-config.json'
config, old_config = bound_config(config_path, raw), bound_config(prior_path, prior)
loaded = load(repo / 'outputs/release/v26-s2-pre/final-build-v279/checker-loaded-image.json')
verify_loaded_config(loaded, config)
passed = ['retained_actual_config_and_loaded_image_match']


def rejects(name, call):
    try:
        call()
    except (AssertionError, KeyError, ValueError, tarfile.TarError, EOFError):
        passed.append(name)
    else:
        raise AssertionError('Accepted invalid case: ' + name)


for key, value in [('Os', 'windows'), ('Architecture', 'arm64')]:
    bad = copy.deepcopy(loaded)
    bad[key] = value
    rejects('loaded_' + key, lambda: verify_loaded_config(bad, config))
bad = copy.deepcopy(loaded)
bad['RootFS']['Layers'].reverse()
rejects('loaded_layer_order', lambda: verify_loaded_config(bad, config))
for key, value in [('Cmd', ['sh', '/wrong']), ('WorkingDir', '/wrong'), ('Env', []), ('Labels', {})]:
    bad = copy.deepcopy(loaded)
    bad['Config'][key] = value
    rejects('loaded_config_' + key, lambda: verify_loaded_config(bad, config))
payload = config_path.read_bytes()
with tempfile.TemporaryDirectory(prefix='s3-config-precheck-', dir=repo / 'work/v27') as directory:
    archive = Path(directory) / 'sample.tar.gz'

    def tar(entries):
        with tarfile.open(archive, 'w:gz') as stream:
            for name, data, kind in entries:
                info = tarfile.TarInfo(name)
                info.type = kind
                if kind == tarfile.REGTYPE:
                    info.size = len(data)
                    stream.addfile(info, io.BytesIO(data))
                else:
                    info.linkname = '/wrong'
                    stream.addfile(info)

    name = raw['manifest']['Config']
    tar([(name, payload, tarfile.REGTYPE)])
    assert extractor.extract_config(archive, raw) == payload
    passed.append('synthetic_tar_retains_exact_real_config_bytes')
    bad = copy.deepcopy(raw)
    bad['image_config']['sha256'] = '0' * 64
    rejects('extract_digest_manifest_disagreement', lambda: extractor.extract_config(archive, bad))
    bad = copy.deepcopy(raw)
    bad['layer_count'] += 1
    rejects('extract_wrong_layer_count', lambda: extractor.extract_config(archive, bad))
    for label, entries in [
        ('absent_member', [('other', payload, tarfile.REGTYPE)]),
        ('duplicate_member', [(name, payload, tarfile.REGTYPE)] * 2),
        ('symlink_member', [(name, b'', tarfile.SYMTYPE)]),
        ('empty_member', [(name, b'', tarfile.REGTYPE)]),
        ('changed_payload', [(name, payload + b' ', tarfile.REGTYPE)]),
        ('parent_path', [('../escape', b'x', tarfile.REGTYPE), (name, payload, tarfile.REGTYPE)]),
        ('absolute_path', [('/escape', b'x', tarfile.REGTYPE), (name, payload, tarfile.REGTYPE)]),
    ]:
        tar(entries)
        rejects('extract_' + label, lambda: extractor.extract_config(archive, raw))
current = {**raw, 'image_config': config}
previous = {**prior, 'image_config': old_config}
manifest = load(repo / 'outputs/release/v26-s2-pre/context-v279/release.json')
resolved, unresolved = content.classify(current, previous, manifest, [])
assert len(resolved) == len(raw['candidates']) == 840 and not unresolved
passed.append('retained_S2_840_candidates_classified_using_new_common_logic_only')
metadata = [item for item in current['candidates'] if item['scope'] == 'image_configuration']
assert len(metadata) == 1
metadata_only = {**current, 'candidates': metadata}
for name, wrong in [
    ('summary_only', raw['image_config']),
    ('changed_email_same_count', json.loads(json.dumps(config).replace('cudatools@nvidia.com', 'changed@example.org'))),
    ('empty_email_config', {}),
]:
    resolved, unresolved = content.classify({**metadata_only, 'image_config': wrong}, previous, manifest, [])
    assert not resolved and len(unresolved) == 1
    passed.append('metadata_reject_' + name)
bad = copy.deepcopy(metadata_only)
bad['candidates'][0]['path'] = 'blobs/sha256/' + '0' * 64
resolved, unresolved = content.classify(bad, previous, manifest, [])
assert not resolved and len(unresolved) == 1
passed.append('metadata_reject_wrong_member')
scripts = [repo / 'work/v27/extract-s3-archive-config-v279.py',
           *[here / name for name in prepared['outputs_sha256']]]
for script in scripts:
    compile(script.read_text(), str(script), 'exec')
immutable = [bus / 'v27C-S2-final-v279.json', bus / 'v27C-S2-handoff-v279.json',
             bus / 'v27C-S3-full-parity-v278.json',
             repo / 'outputs/release/v27-s3/context-v278/release.json',
             repo / 'outputs/release/v26-s2-pre/final-build-v279/SUBMIT.md',
             repo / 'outputs/release/v26-s2-pre/final-build-v279/fallback-chat-handoff-v279.json']
before = {str(path.relative_to(repo)): sha(path) for path in immutable}
assert load(bus / 'v27C-S3-full-parity-v278.json')['verdict'] == 'NO-GO'
outputs = [bus / name for name in ('v27C-S3-k3-import-v279.json', 'v27C-S3-content-v279.json', 'v27C-S3-final-v279.json')]
outputs += [repo / 'work/v27/archive-config-v279/S3-config.json', repo / 'work/v27/archive-config-v279/S3-config-receipt.json']
assert not any(path.exists() for path in outputs)
refusals = []
for script in scripts:
    result = subprocess.run([sys.executable, str(script), '--execute'], capture_output=True, text=True, timeout=30)
    assert result.returncode == 2 and not result.stderr, (script.name, result.stdout, result.stderr)
    response = json.loads(result.stdout)
    assert response['mutated'] is False and (response.get('ship_approved') is False or response.get('archive_approved') is False)
    refusals.append({'script': script.name, 'exit': result.returncode, 'response': response})
    passed.append(script.name + '_missing_artifact_refused_without_mutation')
assert not any(path.exists() for path in outputs)
assert before == {str(path.relative_to(repo)): sha(path) for path in immutable}
assert prepared['originals_sha256'] == {name: sha(here / name) for name in prepared['originals_sha256']}
record = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'verdict': 'GO',
          'scope': 'S3 archive schema operations preparation only; real S3 remains full-parity NO-GO.',
          'checks': passed, 'missing_artifact_refusals': refusals,
          'prepared_receipt_sha256': sha(prepared_path),
          'scripts_sha256': {str(path.relative_to(repo)): sha(path) for path in scripts},
          'preserved_evidence': before, 'originals_preserved': True,
          'separate_checker': True, 'archive_extracted': False, 'Docker_called': False,
          'image_approved': False, 'C4_approved': False, 'ship_approved': False}
target = bus / 'v27C-S3-archive-schema-preparation-v279.json'
with target.open('x') as stream:
    json.dump(record, stream, indent=2)
    stream.write('\n')
print(json.dumps({'receipt': str(target.relative_to(repo)), 'verdict': record['verdict'],
                  'checks': len(passed), 'refusals': len(refusals), 'scope': record['scope']}))
