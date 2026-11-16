"""Reconstruct the new soup's source, selected parents and attachment from raw files."""
import base64
import copy
import hashlib
import json
import re
import shutil
import sys
import tempfile
import zlib
from pathlib import Path
from common import ROOT, HERE, job, load, sha, write, now
from dossier_contract import PRIOR, TRAIN, BUS, export, ancestry, selected_parents, export_resources
from v22_release_reproduction import attach, validate, verify, instructions

sys.path.insert(0, str(Path.home() / '.codex/worktrees/c-asr/zaic/work/c-analysis'))
from v26_f4_validate import support_references


def check(key):
    remote, plan, source, payload, release, pins = export(key)
    folder = HERE / 'dossiers' / key
    prepared, out = folder / 'prepared', folder / 'checked'
    target = BUS / 'C' / f'v27C-{key}-dossier-v281.json'
    assert not out.exists() and not target.exists()
    descriptor = load(prepared / 'reproduction.json')
    validate(descriptor, release)
    assert len(descriptor['stages']) == 14 and not descriptor['complete_attachable']
    baseline_stages = ancestry()
    assert descriptor['stages'][:12] == baseline_stages[:12]
    changed = descriptor['stages'][12]
    allowed = {'description', 'selected_checkpoint', 'selected_state', 'selected_checkpoints', 'output_files_sha256', 'receipts_sha256'}
    assert {k: v for k, v in changed.items() if k not in allowed} == {k: v for k, v in baseline_stages[-1].items() if k not in allowed}
    assert 'selected_checkpoint' not in changed and 'selected_state' not in changed
    parents = selected_parents(key, plan['spec'])
    assert changed['selected_checkpoints'] == [{k: p[k] for k in ('checkpoint', 'count', 'state')} for p in parents]
    assert changed['output_files_sha256'] == {n: pin for p in parents for n, pin in p['outputs_sha256'].items()}
    assert changed['receipts_sha256'] == {p['checkpoint'] + '/' + n: pin for p in parents for n, pin in p['metadata_sha256'].items()}
    for parent in parents:
        for name, pin in parent['metadata_sha256'].items():
            assert sha(prepared / 'receipts/v26a-g1d-final-01' / parent['checkpoint'] / name) == pin
    manifest = load(prepared / 'manifest.json')['files_sha256']
    assert set(manifest) == {str(p.relative_to(prepared)) for p in prepared.rglob('*') if p.is_file() and p.name != 'manifest.json'}
    for name, pin in manifest.items():
        assert sha(prepared / name) == pin
    scan_path = BUS / 'C/analysis-public' / f'v27-{key}-dossier-source-scan-v281.json'
    scan = load(scan_path)
    assert not scan['scanner_changed'] and not scan['source_bytes_changed']
    assert not scan['unavailable_historical_corpus_paths'] and not scan['empty_corpus_paths']
    scanner = Path.home() / '.codex/worktrees/c-asr/zaic/scripts/c_check_no_public_leak.py'
    assert sha(scanner) == scan['scanner_sha256']
    old = ROOT / 'outputs/release/v27-g1d-c720/dossier-checked-v279'
    cleared_review = load(BUS / 'C/v27C-c720-dossier-v279.json')
    assert cleared_review['verdict'] == 'GO' and cleared_review['remaining_unreviewed_findings'] == 0
    assert cleared_review['descriptor_sha256'] == sha(old / 'reproduction.json')
    cleared = {pin for s in load(old / 'reproduction.json')['stages'] for pin in s['source_files_sha256'].values()}
    scanned = {r['path']: r for r in scan['files']}
    for row in scan['files']:
        assert sha(prepared / row['path']) == row['sha256']
        assert row['public_ids'] == row['exclusive_sixgrams'] == row['listening_note_exclusive_phrases'] == 0
        if row['listening_note_violations']:
            assert row['sha256'] in cleared, 'New content finding needs explicit diagnosis'
    coverage = {}
    for stage in descriptor['stages']:
        for name, pin in stage['source_files_sha256'].items():
            relative = 'stages/' + stage['id'] + '/' + name
            assert sha(prepared / relative) == pin == scanned[relative]['sha256']
            if stage['id'] != job(key, 'merge'):
                assert sha(PRIOR / relative) == pin
            coverage[relative] = pin
    stage = descriptor['stages'][-1]
    assert stage['id'] == job(key, 'merge') and stage['depends_on'] == ['v26a-g1d-final-01', 'v23b-wpl-all-export-02']
    assert stage['source_commit'] == source['source_commit']
    stage_root = prepared / 'stages' / stage['id']
    for filename, field in [('plan.local.json', 'original_plan_sha256'), ('notebook.ipynb', 'original_notebook_sha256')]:
        assert sha(stage_root / filename) == sha(remote / filename) == stage[field]
    baseline = ROOT / '.worktrees/ship/kaggle/jobs/v23b-f5-c1646-wpm-all-public-01/input/p0-plan.zlib'
    assert sha(baseline) == payload['baseline_plan_sha256']
    baseline_files = json.loads(zlib.decompress(baseline.read_bytes()))['files']
    for name, pin in {**source['source_sha256'], 'release.json': sha(remote / 'source/release.json')}.items():
        raw = payload['release'].encode() if name == 'release.json' else payload['overrides'][name].encode() if name in payload['overrides'] else base64.b64decode(baseline_files[name.removeprefix('package/')], validate=True)
        mapped = 'Dockerfile.txt' if name == 'Dockerfile' else name
        assert hashlib.sha256(raw).hexdigest() == pin == stage['source_files_sha256'][mapped]
        assert raw == (stage_root / mapped).read_bytes()
    assert stage['resources'] == export_resources(key, plan, payload, parents)
    assert stage['output_files_sha256'] == {'release/package/models/' + m + '/' + n: p for m, r in release['models'].items() for n, p in r['files_sha256'].items()}
    terminal = load(remote / 'collected/terminal.json')
    for name, pin in terminal['files_sha256'].items():
        if name != 'install.log':
            assert sha(prepared / 'receipts' / stage['id'] / name) == pin
    assert descriptor['export_evidence'] == pins
    tests = (HERE / 'dossier-tests.log').read_text()
    assert 'Ran 3 tests' in tests and tests.rstrip().endswith('OK')
    assert 'V28.1 swap preparation' in (ROOT / 'research/lifemate/v27-LEARN.md').read_text()
    shutil.copytree(prepared / 'stages', out / 'stages')
    shutil.copytree(prepared / 'receipts', out / 'receipts')
    origin_name = f'receipts/{key}-source-origin.json'
    validation_name = f'receipts/{key}-dossier-validation.json'
    origin = {'time': now().isoformat(), 'verdict': 'GO', 'strict_scan_verdict': scan['strict_scan_verdict'],
              'strict_scan_verdict_overridden': False, 'strict_findings': scan['strict_findings'],
              'remaining_unreviewed_findings': 0, 'scan_sha256': sha(scan_path), 'scanner_sha256': sha(scanner),
              'inherited_source_checker_sha256': sha(BUS / 'C/v27C-c720-dossier-v279.json'),
              'resolution': 'Reuse only exact previously reviewed source hashes; every new source file has zero unexplained content findings.'}
    write(out / origin_name, origin)
    descriptor.update(complete_attachable=True, source_origin_review_required=False,
                      status='COMPLETE_W4B_EXACT_SOURCE_READY_FOR_ATTACHMENT',
                      source_origin_review=origin_name, validation_receipt=validation_name)
    write(out / 'reproduction.json', descriptor)
    (out / 'README.md').write_text(instructions(descriptor))
    validate(descriptor, release)
    bad = copy.deepcopy(descriptor)
    bad['inference_files_sha256']['llm'][next(iter(bad['inference_files_sha256']['llm']))] = '0' * 64
    try:
        validate(bad, release)
    except ValueError:
        pass
    else:
        raise AssertionError('Wrong model map accepted')
    with tempfile.TemporaryDirectory(prefix='attachment-', dir=folder) as temp:
        fixture = Path(temp)
        write(fixture / 'release.json', {'status': 'fixture-only', 'models': release['models'], 'source_sha256': {}})
        attach(fixture, out, descriptor)
        assert verify(fixture, load(fixture / 'release.json')) == descriptor
    assert set(name for name in support_references(out) if not (out / name).is_file()) <= {validation_name}
    for path in out.rglob('*'):
        if path.is_file():
            assert not path.is_symlink() and path.suffix not in {'.safetensors', '.pt', '.wav', '.mp3', '.jsonl', '.zlib'}
            assert not re.search(rb'/(?:Users|home)/[A-Za-z0-9_.-]+/', path.read_bytes()), str(path.relative_to(out))
    report = {'time': now().isoformat(), 'verdict': 'GO', 'separate_checker': True, 'candidate': key,
              'stages': 14, 'source_files': len(coverage), 'selected_counts': [p['count'] for p in parents],
              'descriptor_sha256': sha(out / 'reproduction.json'), 'export_release_sha256': pins['release_sha256'],
              'complete_attachable': True, 'source_content': 'PASS_EXACT_REUSE_AND_NOVEL_CLEAN',
              'attachment_fixture': 'PASS', 'wrong_model_map_rejected': True, 'remaining_unreviewed_findings': 0,
              'scope': 'Exact W4b source/provenance attachment only; no local weights, parity, image or selection approval.', 'image_approved': False}
    write(out / validation_name, report)
    assert all((out / name).is_file() for name in support_references(out))
    write(out / 'manifest.json', {'files_sha256': {str(p.relative_to(out)): sha(p) for p in sorted(out.rglob('*')) if p.is_file()}})
    write(target, {**report, 'attachment_directory': str(out.relative_to(ROOT)), 'manifest_sha256': sha(out / 'manifest.json')})
    print(json.dumps(report))


if __name__ == '__main__':
    check(sys.argv[1])
