"""Aggregate independently derived S1b gates after CPU3 and VM restoration."""
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[3]
croot = repo / 'outputs/handoff/v22/C'
release = repo / 'outputs/release/v27-s1b'


def load(path):
    return json.loads(Path(path).read_text())


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    smoke_path = croot / 'v27C-S1b-cpu3-independent-review.json'
    if not smoke_path.exists():
        print(json.dumps({'status': 'AWAIT_INDEPENDENT_K4_AND_VM_RESTORATION', 'GO': False}))
        return
    out = croot / 'v27C-S1b-final.json'
    assert not out.exists(), 'Preserve the prior exact-archive final review'
    evidence = {}

    def read(path):
        path = Path(path)
        evidence[str(path.relative_to(repo))] = sha(path)
        return load(path)

    archive = read(croot / 'v27C-S1b-archive.json')
    raw = read(croot / 'analysis-public/v27C-S1b-tar-independent-raw.json')
    source = read(croot / 'v27C-S1b-source.json')
    static = read(croot / 'v27C-S1b-static-prereview.json')
    smoke = read(smoke_path)
    loaded = read(croot / 'v27C-S1b-loaded-image.json')
    k1 = read(release / 'K1.json')
    k2 = read(release / 'portal-static-precheck.json')
    producer_k3 = read(release / 'portal-static-check.json')
    checker_k3_path = croot / 'analysis-public/v27C-S1b-K3.json'
    checker_k3 = read(checker_k3_path)
    manifest = read(release / 'context/release.json')
    original = read(repo / 'outputs/release/v24-solution1-c21-013/context/release.json')
    assert source['verdict'] == archive['verdict'] == 'GO'
    assert source['changed_files'] == ['Dockerfile', 'release.json']
    assert source['all_weights_and_runtime_bytes_identical'] and source['dependency_prefix_identical']
    assert manifest['source_commit'] == original['source_commit'] == source['qualification_source_commit']
    assert manifest['models'] == original['models'] and manifest['controller'] == original['controller']
    assert manifest['status'] == 'sealed' and manifest['watchdog_seconds'] == 30
    assert manifest['internal_seconds'] == 27 and manifest['context_limit'] <= 16384
    release_pin = sha(release / 'context/release.json')
    assert release_pin == source['release_sha256'] == raw['release_sha256'] == smoke['sealed_release_sha256']
    assert archive['raw_report_sha256'] == sha(croot / 'analysis-public/v27C-S1b-tar-independent-raw.json')
    assert archive['K3_report_sha256'] == sha(checker_k3_path)
    assert raw['checksums_match'] and raw['gzip_crc'] == 'PASS' and raw['release_file_matches']
    assert raw['archive_unchanged_during_inspection'] and archive['code_is_real_directory']
    assert archive['symlinks_under_code'] == archive['unresolved_candidates'] == 0
    assert not raw['unrecognized_blobs'] and not raw['extra_application_files']
    assert not raw['missing_application_files'] and not raw['unlisted_model_weights']
    assert all(value['pass'] for value in raw['source_checks'].values())
    assert all(check['verdict'] == 'PASS' for check in (k1, k2, producer_k3, checker_k3))
    assert checker_k3['errors'] == producer_k3['errors'] == []
    assert Path(checker_k3['archive']).resolve() == Path(producer_k3['archive']).resolve() == (repo / raw['archive']).resolve()
    tar = repo / raw['archive']
    before = tar.stat()
    hashes = {'md5': hashlib.md5(), 'sha256': hashlib.sha256()}
    with tar.open('rb') as stream:
        while block := stream.read(8 * 1024 * 1024):
            for digest in hashes.values():
                digest.update(block)
    assert (before.st_size, before.st_mtime_ns) == (tar.stat().st_size, tar.stat().st_mtime_ns)
    assert before.st_size == raw['archive_bytes'] == archive['bytes']
    for name, digest in hashes.items():
        assert digest.hexdigest() == archive[name] == raw[name] == producer_k3['archive_' + name]
    image = loaded['inspect'][0]
    image_id = raw['expected_live_image_id']
    assert loaded['archive_md5'] == archive['md5']
    assert image['Id'] == image_id == k1['image_id'] == smoke['image_id']
    assert image['Os'] == 'linux' and image['Architecture'] == 'amd64'
    assert image['Config']['Cmd'] == ['bash', '/code/predict.sh'] and not image['Config'].get('Entrypoint')
    assert image['Config']['WorkingDir'] == '/code'
    load_log = croot / 'v27C-S1b-docker-load.log'
    assert 'Loaded image' in load_log.read_text()
    evidence[str(load_log.relative_to(repo))] = sha(load_log)
    assert smoke['status'] == 'PASS_CPU3_AND_VM_RESTORATION'
    assert smoke['real_ToolEnv_reexecuted_samples'] == 3
    assert smoke['all_observations_and_final_hashes_match']
    assert smoke['execution_errors'] == smoke['timeouts'] == smoke['kit_exit_code'] == 0
    assert smoke['vm_restoration']['status'] == 'RESTORED'
    assert smoke['vm_restoration']['current_settings_match_original']
    assert smoke['network_proof']['network'] == 'none' and smoke['network_proof']['input_mount_readonly']
    assert static['LLM_below5B_total_below6B'] and static['conservative_total_elements'] < 6_000_000_000
    parity_path = croot / 'analysis-public/v26B-corrected-s1-parity-independent-20261115.json'
    parity = read(parity_path)
    for name, pin in parity['pins'].items():
        assert sha(repo / name) == pin, name
    assert parity['P50_identical'] == 634 and parity['P30_unexplained'] == 0
    assert parity['P30_identical'] + parity['P30_strict_deadline_prefixes'] == 634
    assert parity['notebook_predictions_identical'] == 317
    full = repo / '.worktrees/ship/work/v27/requirements-copy-full.log'
    ruff = repo / '.worktrees/ship/work/v27/requirements-copy-ruff.log'
    assert re.search(r'Ran 2188 tests', full.read_text()) and '\nOK (skipped=48)' in full.read_text()
    assert ruff.read_text().strip() == 'All checks passed!'
    evidence[str(full.relative_to(repo))] = sha(full)
    evidence[str(ruff.relative_to(repo))] = sha(ruff)
    report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'verdict': 'GO',
              'stage': 'C4-S1b', 'archive': str(tar.relative_to(repo)), 'bytes': before.st_size,
              'md5': archive['md5'], 'sha256': archive['sha256'], 'image_id': image_id,
              'release_sha256': release_pin, 'source_commit': manifest['source_commit'],
              'recipe_commit': '17eec84a224f483098595f5c8980c68b47afcb65',
              'K1': 'PASS', 'K2': 'PASS', 'K3_producer': 'PASS', 'K3_checker': 'PASS', 'K4': 'PASS',
              'K3_producer_seconds': producer_k3['seconds'], 'K3_checker_seconds': checker_k3['seconds'],
              'P50_inherited_identical': 634, 'P30_inherited_identical': parity['P30_identical'],
              'P30_verified_deadline_prefixes': parity['P30_strict_deadline_prefixes'],
              'notebook_inherited_identical': 317, 'CPU3_independent_samples': 3,
              'conservative_parameters': static['conservative_total_elements'],
              'source_equality_unchanged_files': source['unchanged_files'],
              'fresh_archive_hashes_rederived': True, 'evidence': evidence,
              'limitations': ['No RTX5090 execution or latency measurement.',
                              'CPU7200s smoke establishes execution and layout, not production30s timing.',
                              'P50 exact-stack reference score52.35; no separately scored production30s Docker output.'],
              'scope': 'Exact S1b layout-repair archive for Sunday portal testing. Original S1 remains invalid. No approval of S2-pre, B22 rehearsal or Monday final selection.',
              'script_sha256': sha(Path(__file__))}
    with out.open('x') as stream:
        json.dump(report, stream, indent=2)
        stream.write('\n')
    print(json.dumps({k: report[k] for k in ('verdict', 'stage', 'md5', 'bytes', 'K4', 'scope')}))


if __name__ == '__main__':
    main()
