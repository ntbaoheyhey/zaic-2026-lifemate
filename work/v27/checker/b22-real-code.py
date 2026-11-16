"""Independently verify the corrected B22 archive and measured swap duration."""
import gzip
import hashlib
import json
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[3]
c_tools = Path.home() / '.codex/worktrees/c-asr/zaic/work/c-rehearsal'
sys.path.insert(0, str(c_tools))
from tar_inspect import inspect_archive, resolved_entry, unlisted_weights, weight_checks


def load(path):
    return json.loads(Path(path).read_text())


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    root = repo / 'outputs/release/v26-s2-pre/rehearsal/b22-real-code-s1-to-f4'
    croot = repo / 'outputs/handoff/v22/C'
    target = croot / 'v27C-B22-real-code.json'
    if not (root / 'result.json').exists():
        print(json.dumps({'status': 'AWAIT_COMPLETE_B22_REHEARSAL', 'GO': False}))
        return
    assert not target.exists(), 'Preserve an existing independent verdict'
    pins = {}

    def read(path):
        pins[str(path.relative_to(repo))] = sha(path)
        return load(path)

    result = read(root / 'result.json')
    assert result['status'] == 'B22_REHEARSAL_ARCHIVE_VERIFIED'
    assert result['production_seal'] is False and result['uploadable'] is False
    if (root / 'resume-failure.json').exists():
        interrupted = read(root / 'resume-failure.json')
        continuation = read(root / 'daemon-continuation.json')
        assert continuation['status'] == 'DAEMON_RESTORED_SAME_IMAGE'
        assert continuation['image_id'] == result['image_id']
        assert continuation['prior_failure_sha256'] == sha(root / 'resume-failure.json')
        assert continuation['interrupted_K2_log_sha256'] == sha(root / 'portal-static-precheck.log')
        assert continuation['download_repeated'] is False and continuation['build_repeated'] is False
        assert continuation['free_gib'] >= 112
        assert datetime.fromisoformat(interrupted['time']) < datetime.fromisoformat(continuation['time'])
        assert result['daemon_continuation_sha256'] == sha(root / 'daemon-continuation.json')
        assert read(root / 'K1-r02.json')['image_id'] == result['image_id']
    recovery = None
    if (root / 'failure.json').exists():
        failure = read(root / 'failure.json')
        recovery = read(root / 'resume-start.json')
        assert failure['type'] == 'AssertionError'
        assert failure['error'] == 'before archive: 90.936GiB below 95GiB'
        assert recovery['status'] == 'RESUME_ARCHIVE_ONLY'
        assert recovery['failure_sha256'] == sha(root / 'failure.json')
        assert result['failure_preserved_sha256'] == sha(root / 'failure.json')
        assert result['resume_receipt_sha256'] == sha(root / 'resume-start.json')
        assert recovery['free_gib'] >= 112
        assert recovery['download_repeated'] is False and recovery['build_repeated'] is False
        assert recovery['interruption_included_in_total'] is True
        assert datetime.fromisoformat(failure['time']) < datetime.fromisoformat(recovery['time'])
        cleanup = read(repo / recovery['cleanup_receipt'])
        assert recovery['cleanup_sha256'] == sha(repo / recovery['cleanup_receipt'])
        assert cleanup['status'] == 'PASS'
    old_root = repo / 'outputs/release/v24-solution1-c21-013/context'
    old = read(old_root / 'release.json')
    export = read(repo / 'outputs/release/v26-s2-pre/weights-export-context/release.json')
    manifest = read(root / 'context/release.json')
    source = read(root / 'source-invariance.json')
    assert manifest['status'] == 'qualification'
    assert manifest['source_commit'] == old['source_commit']
    assert manifest['controller'] == old['controller']
    assert manifest['models'] == export['models']
    assert manifest['models']['asr'] == old['models']['asr']
    assert manifest['models']['llm']['files_sha256'] != old['models']['llm']['files_sha256']
    assert manifest['checkpoint_spec_sha256'] == export['checkpoint_spec_sha256']
    assert manifest['reference_public_sha256'] == export['reference_public_sha256']
    unchanged = {n: p for n, p in old['source_sha256'].items()
                 if n != 'Dockerfile' and not n.startswith(('training_code/', 'qualification/'))}
    assert all(manifest['source_sha256'][n] == p == sha(old_root / n)
               for n, p in unchanged.items())
    assert source['fixed_source_sha256'] == unchanged
    assert sha(root / 'context/Dockerfile') == sha(root / 'Dockerfile.rehearsal')
    assert sha(root / 'context/Dockerfile') == sha(repo / 'outputs/release/v27-s1b/context/Dockerfile')
    assert manifest['source_sha256']['Dockerfile'] == sha(root / 'context/Dockerfile')
    assert source['release_sha256'] == result['release_sha256'] == sha(root / 'context/release.json')
    archive = repo / result['archive']
    assert archive.parent == root and archive.name == 'b22-rehearsal-NOT-FOR-SUBMISSION.tar.gz'
    before = archive.stat()
    digests = {'md5': hashlib.md5(), 'sha256': hashlib.sha256()}
    with archive.open('rb') as stream:
        while block := stream.read(8 * 1024 * 1024):
            for digest in digests.values():
                digest.update(block)
    assert before.st_size == result['bytes']
    assert all(digest.hexdigest() == result[name] for name, digest in digests.items())
    print(json.dumps({'stage': 'independent_archive_hashes', 'status': 'PASS'}), flush=True)
    with gzip.open(archive, 'rb') as stream:
        raw = inspect_archive(stream)
        while stream.read(1024 * 1024):
            pass
    after = archive.stat()
    assert (before.st_size, before.st_ino, before.st_mtime_ns) == (after.st_size, after.st_ino, after.st_mtime_ns)
    final = raw['final_files']
    assert final['code']['type'] == 'directory'
    assert not any(e['type'] == 'symlink' for n, e in final.items() if n.startswith('code/'))
    assert all(raw['required'].values()) and not raw['unrecognized_blobs']
    assert raw['image_config']['os'] == 'linux' and raw['image_config']['architecture'] == 'amd64'
    weights = weight_checks(manifest, final)
    assert all(w['pass'] for w in weights.values())
    assert not unlisted_weights(raw['candidates'], weights)
    for name, pin in manifest['source_sha256'].items():
        entry = resolved_entry(final, 'code/' + name)
        assert entry.get('type') == 'file' and entry.get('sha256') == pin
        assert sha(root / 'context' / name) == pin
    assert resolved_entry(final, 'code/release.json')['sha256'] == result['release_sha256']
    expected = set(manifest['source_sha256']) | {'release.json'}
    for component, model in manifest['models'].items():
        expected.update('package/models/' + component + '/' + n for n in model['files_sha256'])
    actual = {n.removeprefix('code/') for n, entry in final.items()
              if n.startswith('code/') and entry['type'] == 'file'}
    assert actual == expected
    raw.update(archive=str(archive.relative_to(repo)), archive_bytes=before.st_size,
               md5=digests['md5'].hexdigest(), sha256=digests['sha256'].hexdigest(),
               weights=weights, source_files_verified=len(manifest['source_sha256']),
               application_files_verified=len(expected), gzip_crc='PASS')
    raw_path = croot / 'analysis-public/v27C-B22-real-code-raw.json'
    with raw_path.open('x') as stream:
        json.dump(raw, stream, indent=2)
        stream.write('\n')
    pins[str(raw_path.relative_to(repo))] = sha(raw_path)
    producer_k3 = read(root / 'portal-static-check.json')
    k1 = read(root / 'K1.json')
    k2 = read(root / 'portal-static-precheck.json')
    assert all(r['verdict'] == 'PASS' for r in (k1, k2, producer_k3))
    assert producer_k3['archive_md5'] == result['md5']
    assert producer_k3['archive_sha256'] == result['sha256']
    assert Path(producer_k3['archive']).name == archive.name
    independent_k3_path = croot / 'analysis-public/v27C-B22-real-code-K3.json'
    k3_log = croot / 'analysis-public/v27C-B22-real-code-K3.log'
    assert not independent_k3_path.exists()
    with k3_log.open('x') as stream:
        subprocess.run([sys.executable, '-I', str(repo / 'research/lifemate/tools/check_portal_tar.py'),
                        str(archive), '--json', str(independent_k3_path)],
                       stdout=stream, stderr=subprocess.STDOUT, check=True)
    independent_k3 = read(independent_k3_path)
    assert independent_k3['verdict'] == 'PASS' and independent_k3['errors'] == []
    assert Path(independent_k3['archive']).resolve() == archive
    assert (before.st_size, before.st_mtime_ns) == (archive.stat().st_size, archive.stat().st_mtime_ns)
    free_before_load = shutil.disk_usage(root).free / 2**30
    assert free_before_load >= 95
    load_log = croot / 'analysis-public/v27C-B22-real-code-load.log'
    with load_log.open('x') as stream:
        subprocess.run(['docker', 'load', '--input', str(archive)], stdout=stream,
                       stderr=subprocess.STDOUT, check=True)
    assert 'Loaded image' in load_log.read_text()
    pins[str(load_log.relative_to(repo))] = sha(load_log)
    image = json.loads(subprocess.check_output(['docker', 'image', 'inspect', result['image_tag']], text=True))[0]
    assert image['Id'] == result['image_id'] == k1['image_id']
    if recovery:
        assert image['Id'] == recovery['image_id']
    assert image['Os'] == 'linux' and image['Architecture'] == 'amd64'
    assert image['Config']['WorkingDir'] == '/code'
    assert image['Config']['Cmd'] == ['bash', '/code/predict.sh'] and not image['Config'].get('Entrypoint')
    image_path = croot / 'analysis-public/v27C-B22-real-code-loaded-image.json'
    with image_path.open('x') as stream:
        json.dump(image, stream, indent=2)
        stream.write('\n')
    pins[str(image_path.relative_to(repo))] = sha(image_path)
    timer = read(root / 'timer-start.json')
    phases = {name: read(root / (name + '.json')) for name in ('download', 'image', 'duplicate-reclamation')}
    start = datetime.fromisoformat(timer['time'])
    stamps = [start] + [datetime.fromisoformat(phases[name]['time']) for name in phases] + [datetime.fromisoformat(result['time'])]
    assert stamps == sorted(stamps)
    total = (stamps[-1] - start).total_seconds()
    assert abs((root / 'result.json').stat().st_mtime - stamps[-1].timestamp()) < 5
    assert abs((root / 'timer-start.json').stat().st_mtime - start.timestamp()) < 5
    assert abs(total - result['total_including_K1_K2_K3_seconds']) < 5
    assert total <= 10800
    component_deltas = [(b - a).total_seconds() for a, b in zip(stamps, stamps[1:])]
    protected = read(repo / 'outputs/release/v26-s2-pre/resume-check.json')
    for name, pin in protected['protected_files_sha256'].items():
        assert sha(repo / name) == pin
    assert shutil.disk_usage(root).free / 2**30 >= 80
    report = {
        'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'verdict': 'GO',
        'scope': 'Corrected B22 weights-swap feasibility and archive integrity only; not a production release.',
        'archive': result['archive'], 'bytes': before.st_size,
        'md5': digests['md5'].hexdigest(), 'sha256': digests['sha256'].hexdigest(),
        'K1': 'PASS', 'K2': 'PASS', 'K3_producer': 'PASS', 'K3_checker': 'PASS',
        'K3_checker_seconds': independent_k3['seconds'], 'gzip': 'PASS',
        'loaded_image_id': image['Id'], 'independent_docker_load': 'PASS',
        'source_files_rehashed': len(manifest['source_sha256']), 'model_files_rehashed': len(weights),
        'unchanged_S1_source_files': len(unchanged), 'application_files_verified': len(expected),
        'ASR_unchanged': True, 'F4_export_model_pins_match': True,
        'real_code_directory': True, 'symlinks_under_code': 0,
        'total_wall_seconds_rederived': total, 'under_three_hours': True,
        'phase_seconds_rederived': dict(zip(('download', 'staging_and_build', 'payload_and_reclamation', 'K1_K2_export_load_hashes_K3'), component_deltas)),
        'timing_source': 'Ordered raw phase timestamps, cross-checked against receipt file mtimes; not producer elapsed totals.',
        'independent_check_time_excluded_from_swap_measurement': True,
        'disk_interruption_included_in_swap_measurement': bool(recovery),
        'original_failure_preserved_and_recovery_checked': bool(recovery),
        'free_GiB_before_independent_load': free_before_load,
        'protected_files_rehashed': len(protected['protected_files_sha256']),
        'production_delivery_GO': False, 'public_parity_measured': False, 'uploadable': False,
        'evidence': pins, 'script_sha256': sha(Path(__file__)),
        'scan_library_sha256': sha(c_tools / 'tar_inspect.py'),
    }
    with target.open('x') as stream:
        json.dump(report, stream, indent=2)
        stream.write('\n')
    print(json.dumps({k: report[k] for k in ('verdict', 'md5', 'total_wall_seconds_rederived', 'production_delivery_GO')}))


if __name__ == '__main__':
    main()
