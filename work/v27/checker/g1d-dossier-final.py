"""Independently validate the exact G1d dossier and create a clean attachment."""
import copy
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(root / '.worktrees/ship/scripts'), str(root / '.worktrees/ship/src'),
               '/Users/bao/.codex/worktrees/c-asr/zaic/work/c-analysis']
from v22_release_reproduction import attach, instructions, validate, verify
from v26_f4_validate import support_references
from lifemate.run_io import atomic_json

load = lambda p: json.loads(Path(p).read_text())
def sha(path):
    with Path(path).open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()

prior = root / 'outputs/release/v27-s3/g1d-dossier-complete-r03'
out = root / 'outputs/release/v27-s3/g1d-dossier-checked-v278'
scan_path = root / 'outputs/handoff/v22/C/analysis-public/v27-g1d-dossier-source-scan-r01.json'
scan = load(scan_path)
assert scan['status'] == 'UNREVIEWED_SOURCE_FINDINGS'
assert scan['strict_scan_verdict'] == 'fail' and scan['strict_findings'] == 136
assert not scan['unavailable_historical_corpus_paths'] and not scan['empty_corpus_paths']
assert not scan['scanner_changed'] and not scan['source_bytes_changed']
scanner = Path('/Users/bao/.codex/worktrees/c-asr/zaic/scripts/c_check_no_public_leak.py')
assert sha(scanner) == scan['scanner_sha256']
old = root / 'outputs/handoff/v22/C/reproduction-dossier'
for path, key in [(old / 'reproduction.json', 'inherited_descriptor_sha256'),
                  (old / 'receipts/source-origin-review.json', 'inherited_source_review_sha256'),
                  (root / 'outputs/release/v24-solution1-c21-013/release.json', 'S1_source_manifest_sha256'),
                  (root / 'outputs/handoff/v22/C/v26B-s1-tar-final-review.json', 'S1_source_audit_sha256')]:
    assert sha(path) == scan[key]
assert load(old / 'receipts/source-origin-review.json')['status'] == 'PASS_REVIEWED_ALLOWED_SOURCE_ORIGIN'
cleared = {pin for stage in load(old / 'reproduction.json')['stages'] for pin in stage['source_files_sha256'].values()}
cleared.update(load(root / 'outputs/release/v24-solution1-c21-013/release.json')['source_sha256'].values())
row, = scan['new_or_unreviewed_findings']
assert row['path'] == 'stages/v26a-g1d-pilot-03/src/lifemate/native_agent.py'
assert row['public_ids'] == row['exclusive_sixgrams'] == row['listening_note_exclusive_phrases'] == 0
assert row['listening_note_train_spec_overlap'] == row['listening_note_violations'] == 2
review_path = root / 'outputs/handoff/v22/C/v26D-D1-independent-review.json'
review = load(review_path)
assert review['status'] == 'GO' and review['commit'] == '453ae9f1f3cafd4485cefbbfa2f75db458786f77'
raw = subprocess.check_output(['git', 'show', review['commit'] + ':src/lifemate/native_agent.py'], cwd=root)
assert hashlib.sha256(raw).hexdigest() == row['sha256'] == sha(prior / row['path'])
cleared.add(row['sha256'])
scanned = {item['path']: item for item in scan['files']}
for item in scan['files']:
    assert sha(prior / item['path']) == item['sha256']
    assert item['public_ids'] == item['exclusive_sixgrams'] == item['listening_note_exclusive_phrases'] == 0
    if item['listening_note_violations']:
        assert item['sha256'] in cleared

descriptor = load(prior / 'reproduction.json')
export_path = root / 'outputs/release/v27-s3/weights-export-context/release.json'
exported = load(export_path)
validate(descriptor, exported)
assert len(descriptor['stages']) == 13
coverage = {}
for stage in descriptor['stages']:
    for name, pin in stage['source_files_sha256'].items():
        rel = 'stages/' + stage['id'] + '/' + name
        assert sha(prior / rel) == pin == scanned[rel]['sha256']
        coverage[rel] = pin
    if stage['id'] in {'v22a-f5-seg02-r02', 'v26a-g1d-pilot-03'}:
        folder = prior / 'stages' / stage['id']
        plan = load(folder / 'v22-plan.json')
        runtime = load(prior / 'receipts' / stage['id'] / 'input-provenance.json')
        assert plan['pins'] == runtime['file_pins']
        assert plan['config']['pool_pins'] == runtime['pool_pins']
        for name, pin in plan['pins'].items():
            if name in stage['source_files_sha256']:
                assert sha(folder / name) == pin
            elif name.endswith('.py'):
                # The official ToolEnv resides in the pinned training-data asset,
                # not in the source-only reproduction snapshot.
                assert name.startswith('g1-evaluation/data/train/zaic_tools/'), name
        assert sha(folder / 'notebook.ipynb') == stage['original_notebook_sha256']
        metadata = load(prior / 'receipts' / stage['id'] / 'remote-resources.json')
        for item in metadata['resources']:
            assert item['metadata']['isPrivate'] and item['metadata']['currentVersionNumber'] == 1
            if item['kind'] == 'datasets':
                assert [v['versionNumber'] for v in item['metadata']['versions']] == [1]
assert len(coverage) == 1959
assert not out.exists(), 'Preserve previous attempts and diagnose before retrying'
out.mkdir()
shutil.copytree(prior / 'stages', out / 'stages')
shutil.copytree(prior / 'receipts', out / 'receipts')
origin = {'time': datetime.now().astimezone().isoformat(), 'verdict': 'GO',
    'status': 'PASS_EXACT_SOURCE_ORIGIN_REUSE', 'strict_scan_verdict': 'fail',
    'strict_scan_verdict_overridden': False, 'strict_findings': 136,
    'remaining_unreviewed_findings': 0, 'source_files': len(coverage),
    'quarantined_scan_sha256': sha(scan_path), 'scanner_sha256': sha(scanner),
    'reviewed_controller_commit': review['commit'], 'reviewed_controller_source_sha256': row['sha256'],
    'controller_review_sha256': sha(review_path),
    'resolution': 'The sole additional lexical hit is byte-identical to the independently reviewed generic controller. Both matches overlap train/spec vocabulary; no public IDs or exclusive phrases occur. Original scanner failure is preserved.',
    'scope': 'Exact source origin only; no GPU parity, Docker or tar approval.'}
atomic_json(out / 'receipts/g1d-source-origin.json', origin)
descriptor.update(complete_attachable=True, status='COMPLETE_SOURCE_PROVENANCE_READY_FOR_S3_ATTACHMENT',
                  source_origin_review_required=False, source_origin_review='receipts/g1d-source-origin.json',
                  validation_receipt='receipts/g1d-dossier-validation.json')
atomic_json(out / 'reproduction.json', descriptor)
(out / 'README.md').write_text(instructions(descriptor))
validate(descriptor, exported)
negative = []
def rejects(label, operation):
    try:
        operation()
    except ValueError:
        negative.append(label)
    else:
        raise AssertionError('Did not reject: ' + label)
bad = copy.deepcopy(descriptor)
bad['inference_files_sha256']['llm'][next(iter(bad['inference_files_sha256']['llm']))] = '0' * 64
rejects('wrong inference model', lambda: validate(bad, exported))
bad = copy.deepcopy(descriptor)
bad['stages'][0]['resources'][0]['revision'] = None
rejects('missing resource revision', lambda: validate(bad, exported))
bad = copy.deepcopy(descriptor)
bad['stages'][0]['depends_on'] = [bad['stages'][-1]['id']]
rejects('out-of-order dependency', lambda: validate(bad, exported))
with tempfile.TemporaryDirectory(prefix='g1d-source-only-', dir=out.parent) as td:
    fixture = Path(td)
    atomic_json(fixture / 'release.json', {'status': 'fixture-only', 'models': exported['models'], 'source_sha256': {}})
    bad = copy.deepcopy(descriptor)
    bad['stages'][0]['source_files_sha256'][next(iter(bad['stages'][0]['source_files_sha256']))] = '0' * 64
    rejects('corrupt source hash', lambda: attach(fixture, out, bad))
    attach(fixture, out, descriptor)
    live = load(fixture / 'release.json')
    verify(fixture, live)
    for source in out.rglob('*'):
        if source.is_file():
            rel = source.relative_to(out)
            target = fixture / 'training_code' / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            live['source_sha256']['training_code/' + str(rel)] = sha(target)
    atomic_json(fixture / 'release.json', live)
    assert verify(fixture, live) == descriptor
    missing = [ref for ref in support_references(out) if not (out / ref).is_file()]
    assert set(missing) <= {'receipts/g1d-dossier-validation.json'}, missing
host_paths = []
for path in out.rglob('*'):
    if not path.is_file():
        continue
    assert not path.is_symlink()
    assert path.suffix not in {'.safetensors', '.pt', '.wav', '.mp3', '.jsonl', '.zlib'}
    if re.search(rb'/(?:Users|home)/[A-Za-z0-9_.-]+/', path.read_bytes()):
        host_paths.append(str(path.relative_to(out)))
assert not host_paths, host_paths
receipt = {'time': datetime.now().astimezone().isoformat(), 'verdict': 'GO',
    'status': 'PASS_SOURCE_ONLY_DOSSIER_VALIDATION', 'stages': 13, 'source_files': len(coverage),
    'descriptor_sha256': sha(out / 'reproduction.json'), 'export_release_sha256': sha(export_path),
    'source_file_map_sha256': hashlib.sha256(json.dumps(coverage, sort_keys=True).encode()).hexdigest(),
    'schema_and_stage_order': 'PASS', 'source_byte_hashes': 'PASS', 'source_origin': 'PASS_EXACT_REUSE',
    'model_hash_maps_against_export': 'PASS', 'delivered_relative_references': 'PASS',
    'source_only_attach_verify_fixture': 'PASS', 'negative_cases_rejected': negative,
    'no_model_loaded': True, 'GPU_parity_measured': False, 'tar_GO': False}
atomic_json(out / 'receipts/g1d-dossier-validation.json', receipt)
assert all((out / ref).is_file() for ref in support_references(out))
index = {str(p.relative_to(out)): {'sha256': sha(p), 'bytes': p.stat().st_size} for p in sorted(out.rglob('*')) if p.is_file()}
atomic_json(out / 'FILES.json', {'format': 'lifemate-dossier-file-index', 'files': index, 'excludes': ['FILES.json', 'manifest.json']})
atomic_json(out / 'manifest.json', {'format': 'lifemate-g1d-reproduction-dossier',
    'descriptor_sha256': sha(out / 'reproduction.json'), 'status': descriptor['status'],
    'files_sha256': {**{k: v['sha256'] for k, v in index.items()}, 'FILES.json': sha(out / 'FILES.json')}})
atomic_json(root / 'outputs/handoff/v22/C/v27C-G1d-dossier.json', {
    **receipt, 'attachment_directory': str(out.relative_to(root)),
    'manifest_sha256': sha(out / 'manifest.json'), 'origin_review_sha256': sha(out / 'receipts/g1d-source-origin.json')})
print(json.dumps(receipt))
