"""Independently review c720 source provenance and create a checked attachment."""
import ast
import base64
import copy
import hashlib
import json
import re
import shutil
import sys
import tempfile
import zlib
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root / 'work/v27'))
from c720_export_contract_v279 import BASE, BUS, JOB, REMOTE, evidence, load, sha
from v22_release_reproduction import attach, instructions, validate, verify

sys.path.insert(0, str(Path.home() / '.codex/worktrees/c-asr/zaic/work/c-analysis'))
from v26_f4_validate import support_references

prior = BASE / 'dossier-complete-v279-r02'
out = BASE / 'dossier-checked-v279'
target = BUS / 'C/v27C-c720-dossier-v279.json'
assert not out.exists() and not target.exists()
release, terminal, export_pins = evidence()
descriptor = load(prior / 'reproduction.json')
validate(descriptor, release)
assert len(descriptor['stages']) == 14 and not descriptor['complete_attachable']
ancestry = load(BUS / 'C/v27C-c720-training-dossier-v279.json')
draft = BASE / 'training-dossier-v279/draft.json'
assert ancestry['verdict'] == 'GO' and ancestry['draft_sha256'] == sha(draft)
assert descriptor['stages'][:-1] == load(draft)['stages']
for name, pin in load(prior / 'manifest.json')['files_sha256'].items():
    assert sha(prior / name) == pin
scan_path = BUS / 'C/analysis-public/v27-c720-dossier-source-scan-r01.json'
scan = load(scan_path)
assert not scan['scanner_changed'] and not scan['source_bytes_changed']
assert not scan['unavailable_historical_corpus_paths'] and not scan['empty_corpus_paths']
scanner = Path.home() / '.codex/worktrees/c-asr/zaic/scripts/c_check_no_public_leak.py'
assert sha(scanner) == scan['scanner_sha256']
old = root / 'outputs/release/v27-s3/g1d-dossier-checked-v278'
old_check = load(BUS / 'C/v27C-G1d-dossier.json')
assert old_check['verdict'] == 'GO' and old_check['descriptor_sha256'] == sha(old / 'reproduction.json')
assert old_check['origin_review_sha256'] == sha(old / 'receipts/g1d-source-origin.json')
cleared = {pin for path in (old / 'reproduction.json', BUS / 'C/reproduction-dossier/reproduction.json')
           for stage in load(path)['stages'] for pin in stage['source_files_sha256'].values()}
cleared.update(load(root / 'outputs/release/v24-solution1-c21-013/release.json')['source_sha256'].values())
assert len(scan['new_or_unreviewed_findings']) == 2
assert {row['sha256'] for row in scan['new_or_unreviewed_findings']} == {'29abdb56da9d1edd0d5f14cef810017d7877c12f563969218311a90522ae935a'}
for row in scan['files']:
    assert sha(prior / row['path']) == row['sha256']
    assert row['public_ids'] == row['exclusive_sixgrams'] == row['listening_note_exclusive_phrases'] == 0
    if row['listening_note_violations']:
        assert row['sha256'] in cleared
scanned = {row['path']: row for row in scan['files']}
coverage = {}
for stage in descriptor['stages']:
    for name, pin in stage['source_files_sha256'].items():
        rel = 'stages/' + stage['id'] + '/' + name
        assert sha(prior / rel) == pin == scanned[rel]['sha256']
        if stage['id'] != JOB:
            assert sha(BASE / 'training-dossier-v279' / rel) == pin
        coverage[rel] = pin
stage = descriptor['stages'][-1]
assert stage['id'] == JOB and stage['depends_on'] == ['v26a-g1d-final-01', 'v23b-wpl-all-export-02']
plan = load(REMOTE / 'plan.local.json')
source = load(REMOTE / 'source/release.json')
folder = prior / 'stages' / JOB
assert stage['source_commit'] == source['source_commit']
assert sha(folder / 'notebook.ipynb') == stage['original_notebook_sha256'] == sha(REMOTE / 'notebook.ipynb')
assert sha(folder / 'plan.local.json') == stage['original_plan_sha256'] == sha(REMOTE / 'plan.local.json')
tree = ast.parse(''.join(load(folder / 'notebook.ipynb')['cells'][0]['source']))
assignments = {n.targets[0].id: n.value for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)}
assert ast.literal_eval(assignments['plan']) == plan
payload = json.loads(zlib.decompress(base64.b64decode(ast.literal_eval(assignments['payload'].args[0].args[0].args[0]), validate=True)))
baseline = root / '.worktrees/ship/kaggle/jobs/v23b-f5-c1646-wpm-all-public-01/input/p0-plan.zlib'
assert sha(baseline) == payload['baseline_plan_sha256']
baseline_files = json.loads(zlib.decompress(baseline.read_bytes()))['files']
for name, pin in {**source['source_sha256'], 'release.json': sha(REMOTE / 'source/release.json')}.items():
    mapped = 'Dockerfile.txt' if name == 'Dockerfile' else name
    raw = payload['release'].encode() if name == 'release.json' else payload['overrides'][name].encode() if name in payload['overrides'] else base64.b64decode(baseline_files[name.removeprefix('package/')], validate=True)
    assert hashlib.sha256(raw).hexdigest() == pin == stage['source_files_sha256'][mapped]
    assert raw == (folder / mapped).read_bytes()
assert stage['output_files_sha256'] == {'release/package/models/' + model + '/' + name: pin for model, record in release['models'].items() for name, pin in record['files_sha256'].items()}
meta = load(prior / 'receipts' / JOB / 'remote-resources.json')
assert meta['kernel']['isPrivate'] and meta['kernel']['currentVersionNumber'] == 1
assert len(stage['resources']) == len(meta['resources']) + 1 == 4
cp = root / 'outputs/kaggle/v26a-g1d-final-01/collected/fit/checkpoints/c00000720'
resume = load(cp / 'resume-receipt.json')
for item, resource in zip(meta['resources'], stage['resources'][:-1], strict=True):
    assert item['metadata']['isPrivate'] and item['metadata']['currentVersionNumber'] == 1
    assert item['ref'] in resource['url'] and resource['revision'] == '1'
    if item['kind'] == 'datasets':
        expected = plan['asr']['files_sha256'] if 'wpl-all-inference' in item['ref'] else {payload['baseline_plan_name']: payload['baseline_plan_sha256']}
        assert [v['versionNumber'] for v in item['metadata']['versions']] == [1]
    else:
        assert item['ref'].endswith('v26a-g1d-final-01')
        prefix = 'fit/checkpoints/c00000720/'
        expected = {prefix + key: pin for key, pin in resume['files_sha256'].items() if key.startswith('adapter/') or key in {'training.json', 'input-provenance.json'}}
    assert resource['files_sha256'] == expected
assert stage['resources'][-1]['files_sha256'] == plan['spec']['base_sha256']
assert stage['resources'][-1]['revision'] == plan['model']['base_revision']
for name, pin in terminal['files_sha256'].items():
    if name != 'install.log':
        assert sha(prior / 'receipts' / JOB / name) == pin
shutil.copytree(prior / 'stages', out / 'stages')
shutil.copytree(prior / 'receipts', out / 'receipts')
now = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
origin = {'time': now, 'verdict': 'GO', 'strict_scan_verdict': scan['strict_scan_verdict'],
    'strict_scan_verdict_overridden': False, 'strict_findings': scan['strict_findings'], 'remaining_unreviewed_findings': 0,
    'scan_sha256': sha(scan_path), 'scanner_sha256': sha(scanner), 'prior_origin_review_sha256': old_check['origin_review_sha256'],
    'resolution': 'Both additional rows have the identical previously reviewed generic controller source hash; no public IDs or exclusive phrases. Novel training/export source files have no unexplained findings.'}
def save(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n')
save(out / 'receipts/c720-source-origin.json', origin)
descriptor.update(complete_attachable=True, source_origin_review_required=False,
    status='COMPLETE_C720_SOURCE_PROVENANCE_READY_FOR_ATTACHMENT', source_origin_review='receipts/c720-source-origin.json',
    validation_receipt='receipts/c720-dossier-validation.json')
save(out / 'reproduction.json', descriptor)
(out / 'README.md').write_text(instructions(descriptor))
validate(descriptor, release)
bad = copy.deepcopy(descriptor)
bad['inference_files_sha256']['llm'][next(iter(bad['inference_files_sha256']['llm']))] = '0' * 64
try:
    validate(bad, release)
except ValueError:
    pass
else:
    raise AssertionError('Wrong model map was accepted')
with tempfile.TemporaryDirectory(prefix='c720-attach-', dir=BASE) as temp:
    fixture = Path(temp)
    save(fixture / 'release.json', {'status': 'fixture-only', 'models': release['models'], 'source_sha256': {}})
    attach(fixture, out, descriptor)
    assert verify(fixture, load(fixture / 'release.json')) == descriptor
missing = [name for name in support_references(out) if not (out / name).is_file()]
assert set(missing) <= {'receipts/c720-dossier-validation.json'}, missing
for path in out.rglob('*'):
    if path.is_file():
        assert not path.is_symlink() and path.suffix not in {'.safetensors', '.pt', '.wav', '.mp3', '.jsonl', '.zlib'}
        assert not re.search(rb'/(?:Users|home)/[A-Za-z0-9_.-]+/', path.read_bytes()), str(path.relative_to(out))
report = {'time': now, 'verdict': 'GO', 'separate_checker': True, 'stages': 14, 'source_files': len(coverage),
    'descriptor_sha256': sha(out / 'reproduction.json'), 'export_release_sha256': export_pins['release_sha256'],
    'complete_attachable': True, 'source_content': 'PASS_EXACT_REUSE_AND_NOVEL_CLEAN',
    'attachment_fixture': 'PASS', 'wrong_model_map_rejected': True, 'remaining_unreviewed_findings': 0,
    'scope': 'Complete c720 source/provenance attachment only; no local tensor, parity or image approval.', 'image_approved': False}
save(out / 'receipts/c720-dossier-validation.json', report)
assert all((out / name).is_file() for name in support_references(out))
save(out / 'manifest.json', {'files_sha256': {str(p.relative_to(out)): sha(p) for p in sorted(out.rglob('*')) if p.is_file()}})
save(target, {**report, 'attachment_directory': str(out.relative_to(root)), 'manifest_sha256': sha(out / 'manifest.json')})
print(json.dumps(report))
