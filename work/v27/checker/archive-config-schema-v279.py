"""Separately verify real config bindings and adverse schema/classification cases."""
import ast
import copy
import hashlib
import importlib.util
import json
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from archive_config_v279 import bound_config, verify_loaded_config

repo = Path(__file__).resolve().parents[3]
here = Path(__file__).parent
bus = repo / 'outputs/handoff/v22/C'
load = lambda p: json.loads(p.read_text())
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
extraction = load(repo / 'work/v27/archive-config-v279/receipt.json')
configs, raws = {}, {}
evidence = {}
for label, row in extraction['records'].items():
    raw_path = repo / row['raw_report']
    raw = load(raw_path)
    assert sha(raw_path) == row['raw_report_sha256']
    path = repo / row['config']
    configs[label] = bound_config(path, raw)
    assert sha(path) == row['config_sha256'] == raw['image_config']['sha256']
    archive = (repo / row['archive']).stat()
    assert (archive.st_ino, archive.st_size, archive.st_mtime_ns) == (row['archive_inode'], row['archive_bytes'], row['archive_mtime_ns'])
    raws[label] = raw
    evidence[row['raw_report']] = sha(raw_path)
    evidence[row['config']] = sha(path)
image_id = load(repo / 'outputs/release/v26-s2-pre/final-build-v279/image.json')['image_id']
image = json.loads(subprocess.check_output(['docker', 'image', 'inspect', image_id]))[0]
verify_loaded_config(image, configs['S2'])
passed = ['real_archive_config_matches_loaded_image_exactly']


def rejects(name, call):
    try:
        call()
    except (AssertionError, KeyError):
        passed.append(name)
    else:
        raise AssertionError('Accepted invalid case: ' + name)


bad = copy.deepcopy(raws['S2'])
bad['image_config']['sha256'] = '0' * 64
rejects('wrong_config_digest', lambda: bound_config(repo / 'work/v27/archive-config-v279/S2-config.json', bad))
bad = copy.deepcopy(raws['S2'])
bad['manifest']['Config'] = 'blobs/sha256/' + '0' * 64
rejects('wrong_manifest_member', lambda: bound_config(repo / 'work/v27/archive-config-v279/S2-config.json', bad))
for key, value in [('Os', 'windows'), ('Architecture', 'arm64')]:
    wrong = copy.deepcopy(image)
    wrong[key] = value
    rejects('wrong_' + key, lambda: verify_loaded_config(wrong, configs['S2']))
wrong = copy.deepcopy(image)
wrong['RootFS']['Layers'].reverse()
rejects('reordered_rootfs', lambda: verify_loaded_config(wrong, configs['S2']))
for key, value in [('Cmd', ['sh', '/wrong.sh']), ('WorkingDir', '/opt'), ('Env', []), ('Labels', {})]:
    wrong = copy.deepcopy(image)
    wrong['Config'][key] = value
    rejects('wrong_config_' + key, lambda: verify_loaded_config(wrong, configs['S2']))
spec = importlib.util.spec_from_file_location('content_repaired', here / 's2-content-v279r.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
current = {**raws['S2'], 'image_config': configs['S2']}
previous = {**raws['S1b'], 'image_config': configs['S1b']}
manifest = load(repo / 'outputs/release/v26-s2-pre/context-v279/release.json')
metadata = [r for r in current['candidates'] if r['scope'] == 'image_configuration']
assert len(metadata) == 1
current_metadata = {**current, 'candidates': metadata}
resolved, unresolved = module.classify(current_metadata, previous, manifest, [])
assert len(resolved) == 1 and not unresolved
passed.append('real_bound_vendor_metadata_literals_match')
for label, bad_config in [('summary_only', raws['S2']['image_config']),
                          ('changed_same_count_email', json.loads(json.dumps(configs['S2']).replace('cudatools@nvidia.com', 'changed@example.org')))]:
    resolved, unresolved = module.classify({**current_metadata, 'image_config': bad_config}, previous, manifest, [])
    assert not resolved and len(unresolved) == 1
    passed.append('reject_metadata_' + label)
wrong_metadata = copy.deepcopy(metadata)
wrong_metadata[0]['path'] = 'blobs/sha256/' + '0' * 64
resolved, unresolved = module.classify({**current_metadata, 'candidates': wrong_metadata}, previous, manifest, [])
assert not resolved and len(unresolved) == 1
passed.append('reject_metadata_wrong_member')
tree = ast.parse((here / 's2-k3-postload-v279-r02.py').read_text())
assert not any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ('run', 'Popen') for n in ast.walk(tree))
passed.append('postload_continuation_cannot_repeat_import_or_K3')
resolved, unresolved = module.classify(current, previous, manifest, [])
record = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'verdict': 'GO',
          'scope': 'Config schema repair only; no image/archive/C4 approval.',
          'checks': passed, 'actual_content_preflight_resolved': len(resolved),
          'actual_content_preflight_unresolved': len(unresolved), 'evidence': evidence,
          'scripts': {p.name: sha(p) for p in [here / n for n in ('archive_config_v279.py', 's2-k3-postload-v279-r02.py', 's2-content-v279r.py', 's2-final-v279r.py')]},
          'separate_checker': True, 'archive_approved': False, 'ship_approved': False}
with (bus / 'v27C-archive-config-schema-v279.json').open('x') as stream:
    json.dump(record, stream, indent=2)
    stream.write('\n')
print(json.dumps({k: record[k] for k in ('verdict', 'checks', 'actual_content_preflight_resolved', 'actual_content_preflight_unresolved', 'scope')}))
